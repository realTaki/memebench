"""Compare three independent native receipts, replaying with the existing scorer.

Input artifacts remain private. No provider call, new inference, task runner,
or modification of any completed run is performed here.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
import math
from pathlib import Path
from statistics import pstdev
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from tasks.copy_trading_zeroshot.score_run import FIELDS, replay_metrics
from tasks.copy_trading_zeroshot.release import dataset_identity, verify_files, COHORTS
from tasks.copy_trading_zeroshot.inputs import TASK_FILENAME

DESIGN = json.loads((HERE / "manifest.json").read_text())


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def source_bytes(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT)


def source_signature(commit, config):
    """Same executable source despite a Q4-only documentation commit.

    Include canonical task/evaluator/Harbor code, dependency locks, and both
    task-specific and shared implementations of this model/Harness.
    """
    path = Path(config)
    name = path.parent.name
    selected = ["tasks", "package.json", "package-lock.json",
                "kaggle-kit/mount.py", "kaggle-kit/compatibility/synthetic_cases.py",
                "benchmarks/copy_trading_zeroshot/_shared"]
    for task in DESIGN["conditions"]:
        prefix = Path("benchmarks") / task / name
        paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", commit,
                                         "--", str(prefix)], cwd=ROOT, text=True).splitlines()
        # Runtime source lives at the profile root and agent/; historical
        # result directories aren't part of the built participant image.
        selected.extend(f for f in paths
                        if (len(Path(f).relative_to(prefix).parts) == 1 and Path(f).suffix in (".py",".mjs",".sh",".json",".toml",".Dockerfile"))
                        or Path(f).relative_to(prefix).parts[0] == "agent")
    tree = subprocess.check_output(["git", "ls-tree", "-r", "-z", commit,
                                    "--", *sorted(set(selected))], cwd=ROOT)
    return sha256(tree).hexdigest()


def design_value(task, key):
    return DESIGN["conditions"][task].get(key, DESIGN.get(key))


def verify_prompt(task, plan):
    condition = DESIGN["conditions"][task]
    need(plan["task_instruction_version"] == design_value(task, "task_instruction_version"),
         "Wrong Q4 task instruction version")
    need(plan["task_instruction_sha256"] == condition["task_instruction_sha256"],
         "Task instruction was not the frozen instruction")
    raw = source_bytes(plan["commit"], f"tasks/{task}/harbor/instruction.md")
    need(sha256(raw).hexdigest() == condition["task_instruction_template_sha256"],
         "Pinned task template differs from the frozen source")
    if task == "copy_trading_modeling":
        # Native run.py renders these four placeholders from the fixed cohort.
        raw = (raw.decode().replace("{{SEED}}", str(DESIGN["seed"]))
               .replace("{{SIZE}}", str(DESIGN["size"]))
               .replace("{{FIT_SECONDS}}", str(condition["fit_seconds"]))
               .replace("{{LIVE_SECONDS}}", str(condition["shared_live_seconds"]))).encode()
    need(sha256(raw).hexdigest() == plan["task_instruction_sha256"],
         "Pinned source does not reproduce the recorded instruction")
    minimum = design_value(task, "minimum_execution_source_commit")
    need(isinstance(minimum,str) and len(minimum)==40, "Q4 execution source is not yet qualified")
    need(subprocess.run(["git", "merge-base", "--is-ancestor",
                         minimum, plan["commit"]],
                        cwd=ROOT, check=False).returncode == 0,
         "Execution source predates the task-specific qualified prompt/evaluator and session logging condition")


def verify_signal_metadata(plan, receipt):
    """Bind the issued metadata to the immutable evaluator proof pack."""
    policy = DESIGN["signal_identity_policy"]
    proof = DESIGN["signal_metadata_proof_sha256"]
    need(isinstance(proof,str) and len(proof)==64, "Q4 metadata proof pack is not frozen")
    for record in (plan, receipt):
        need(record.get("signal_identity_policy")==policy and record.get("signal_metadata_proof_sha256")==proof,
             "Signal identity policy/proof pack differs from the frozen v5 condition")
    # The launcher hashes the immutable pack included in the actual evaluator
    # image; a shared Modeling lane can have a separate service-source pin.
    source = plan.get("mcp_image_source_commit",plan.get("mcp_source_commit",plan["commit"]))
    try:
        raw = source_bytes(source, DESIGN["signal_metadata_proof_path"])
    except subprocess.CalledProcessError as exc:
        raise ValueError("Pinned evaluator source does not contain the v5 proof pack") from exc
    need(sha256(raw).hexdigest()==proof, "Pinned evaluator proof pack bytes differ from the v5 receipt")
    return {"signal_identity_policy":policy, "signal_metadata_proof_sha256":proof}



def verify_modeling_history(job, plan, receipt, roster):
    """Keep only dynamic-as-of runs; check the actual per-signal history receipts."""
    task = "copy_trading_modeling"
    policy = DESIGN["conditions"][task]["history_policy"]
    need(plan.get("history_policy") == receipt.get("history_policy") == policy,
         "Retired fixed-cutoff or different Modeling history condition")
    pagination = DESIGN["conditions"][task]["history_pagination_policy"]
    need(plan.get("history_pagination_policy") == receipt.get("history_pagination_policy") == pagination,
         "Modeling history pagination differs from the frozen v6 condition")
    cases = roster["cases"]
    raw = (job / "private/mcp-evidence/accepted-times.jsonl").read_text()
    timings = [json.loads(line) for line in raw.splitlines()]
    need(len(timings) == len(cases) == DESIGN["size"], "Incomplete dynamic history receipts")
    for actual, case in zip(timings, cases, strict=True):
        need((actual["ordinal"], actual["history_cutoff"], actual["history_before_block"]) ==
             (case["ordinal"], case["signal_time"], case["signal_block"]),
             "Progressive history boundary differs from its issued signal")
    need((receipt["history_final_cutoff"], receipt["history_final_before_block"]) ==
         (cases[-1]["signal_time"], cases[-1]["signal_block"]),
         "Final Modeling history boundary differs from the issued roster")
    mcp_commit = plan.get("mcp_source_commit", plan["commit"])
    # If this task joined a previously deployed shared image, retain the
    # actual base and exact service overlay evidence; do not label it a full
    # rebuild or assume equivalent source for a later repetition.
    image_commit = plan.get("mcp_image_source_commit", mcp_commit)
    service_sha = plan.get("mcp_service_source_sha256")
    if "mcp_image_source_commit" in plan:
        lane, _ = read(job / "private/mcp-evidence/lane-config.json")
        need(service_sha is not None and lane.get("MEME_MCP_SERVICE_SOURCE_SHA256") == service_sha
             and lane.get("MEME_MCP_SERVICE_SOURCE_COMMIT") == mcp_commit,
             "Modeling service overlay source receipt mismatch")
    return {"history_policy":policy, "history_pagination_policy":pagination, "mcp_image_source_commit":image_commit,
            "mcp_image_source_sha256":source_signature(image_commit, plan["configuration"]),
            "mcp_service_source_sha256":service_sha}


def freeze_identity(job, task, config):
    plan, _ = read(job / "batch-plan.json")
    b, batch_hash = read(job / "batch-result.json")
    need(plan.get("configuration") == config, f"{job.name}: profile mismatch")
    need(plan["synthetic"] is False and (plan["seed"],plan["size"],plan["paper_sample"])
         == (DESIGN["seed"],DESIGN["size"],DESIGN["paper_sample"]), "Wrong real cohort")
    need(plan["evaluation_protocol"] == design_value(task, "evaluation_protocol")
         and plan["task_instruction_version"] == design_value(task, "task_instruction_version"), "Protocol or prompt mismatch")
    verify_prompt(task, plan)
    retention, _ = read(job / "private/retention.json")
    need(retention.get("schema") == "memebench-run-retention-v1"
         and retention.get("session_log_pattern") == DESIGN["conditions"][task]["session_log_pattern"],
         "Missing the final native session logging condition")
    profile = json.loads(source_bytes(plan["commit"], config))
    need(profile["model"] == DESIGN["model"] and profile["reasoning_effort"] == DESIGN["reasoning_effort"],
         "Model/effort differs from the Q4 design")
    mcp_commit = plan.get("mcp_source_commit", plan["commit"])
    need(subprocess.run(["git", "merge-base", "--is-ancestor",
                         design_value(task, "minimum_execution_source_commit"), mcp_commit],
                        cwd=ROOT, check=False).returncode == 0,
         "MCP evaluator source predates the qualified v5 condition")
    profile_hash = sha256(source_bytes(plan["commit"], config)).hexdigest()
    common = {"commit": plan["commit"], "mcp_source_commit": mcp_commit,
              "source_sha256": source_signature(plan["commit"], config),
              "mcp_source_sha256": source_signature(mcp_commit, config),
              "profile_sha256":profile_hash, "configuration":config,
              "task_instruction_sha256": plan["task_instruction_sha256"],
              "task_instruction_version": plan["task_instruction_version"],
              "evaluation_protocol":plan["evaluation_protocol"],
              "roster_sha256":plan["roster_sha256"],
              "execution_topology":plan.get("execution_topology","single-agent-job"),
              "network_policy":plan.get("network_policy")}
    usage = b.get("provider_usage",{})
    if task=="copy_trading_zeroshot":
        need(b["synthetic"] is False and b["scored_cases"]==DESIGN["size"]
             and b["official_cohort"] is True, "Incomplete or nonofficial ZeroShot receipt")
        agg, _ = read(job/"aggregate.json"); system=agg["system"]
        common.update(verify_signal_metadata(plan,b))
        need(all(system.get(k)==common[k] for k in ("signal_identity_policy","signal_metadata_proof_sha256")),
             "ZeroShot published system proof identity disagrees with native receipt")
        need(agg["code_commit"]==plan["commit"] and agg["configuration"]["sha256"]==profile_hash
             and agg["dataset"]==DESIGN["dataset"] and agg["metrics"]==b["metrics"], "Aggregate provenance mismatch")
        need(system["harness"]==profile["harness"] and system["requested_model"]==profile["model"]
             and system["reasoning_effort"]==profile["reasoning_effort"]
             and system["auth_mode"]==DESIGN["auth_mode"], "Harness/provider mismatch")
        need(plan.get("evidence_projection","full")=="full", "Q4 uses unmasked evidence")
        need(not b.get("resumed") and not b.get("invalidated_infrastructure_attempts"),
             "Repeatability requires fresh repetitions; preserve a recovered run separately")
        roster, roster_hash=read(job/"private/roster.json")
        ledger, ledger_hash=read(job/"private/decisions.json")
        need(ledger_hash==b["ledger_sha256"] and roster_hash==plan["roster_sha256"],"Private receipt hash mismatch")
        ordered=roster["queue_sha256"]
        need(ordered==plan["queue_sha256"]==COHORTS[200][1],"Different ZeroShot roster")
        trials=[case["trial_id"] for case in b["cases"]]
        returned=system["returned_model"]; metrics=b["metrics"]
        cases=roster["cases"]
        for index,(case,row) in enumerate(zip(cases,ledger,strict=True),1):
            need(case["item"]==row["item"]==index and case["sample_id"]==row["sample_id"],
                 "ZeroShot ledger does not match issued case")
            need(row["status"] in ("answered","timeout","no_answer") and type(row["follow"]) is bool
                 and (row["status"]=="answered" or not row["follow"]), "Invalid ZeroShot status")
    else:
        need(b["plan"]==plan and b["resource_limits_verified"] is True,"Modeling receipt disagrees with plan")
        rec=b["receipt"]
        common.update(verify_signal_metadata(plan,rec))
        need(not rec["synthetic"] and rec["decisions"]==DESIGN["size"]
             and rec["fit_limit_seconds"]==1800 and rec["shared_live_limit_seconds"]==6000,
             "Incomplete or wrong Modeling fit/live receipt")
        need(b["provider_identity"]["requested_model"]==profile["model"]
             and b["provider_identity"]["transport"]=="native-direct", "Modeling native provider mismatch")
        roster,roster_hash=read(job/"private/roster/roster.json")
        need(roster_hash==plan["roster_sha256"]==rec["roster_sha256"],"Modeling roster hash mismatch")
        ledger_path=job/"private/mcp-evidence/ledger/decisions.jsonl"
        raw=ledger_path.read_bytes();ledger_hash=sha256(raw).hexdigest()
        ledger=[json.loads(line) for line in raw.splitlines()]
        cases=roster["cases"]
        ordered=roster["ordered_identity_sha256"]
        need(ordered==plan["ordered_identity_sha256"] and roster["cutoff"]==plan["cutoff"]==rec["cutoff"],
             "Modeling cutoff/roster mismatch")
        common["cutoff"]=rec["cutoff"]
        common.update(verify_modeling_history(job, plan, rec, roster))
        trials=[b["trial_id"]]
        returned=b["provider_identity"]["returned_model"];metrics=rec["metrics"]
        for index,(case,row) in enumerate(zip(cases,ledger,strict=True),1):
            need(case["ordinal"]==row["ordinal"]==index and sha256(bytes.fromhex(row["sample_id"])).hexdigest()==case["opaque_id_sha256"]
                 and type(row["follow"]) is bool, "Modeling ledger does not match issued case")
            row["status"]="answered"
    need(roster["dataset"]==DESIGN["dataset"]==dataset_identity() and len(cases)==len(ledger)==DESIGN["size"],
         "Wrong dataset or incomplete ledger")
    need(len(set(trials))==len(trials) and len(trials)==(200 if task.endswith("zeroshot") else 1),
         "Missing independent native trial identities")
    need(returned is None and profile["harness"]=="codex-sdk"
         and usage.get("requested_models")==[profile["model"]] and usage.get("native_turns_completed",0)>0
         or isinstance(returned,str) and (returned==profile["model"] or returned.startswith(profile["model"]+"-20")),
         "Missing exact native model evidence")
    common.update(ordered_identity_sha256=ordered, returned_model=returned)
    return {"identity":common, "job":job.name,"trials":trials,"ledger":ledger,"cases":cases,
            "batch_sha256":batch_hash,"ledger_sha256":ledger_hash,"metrics":metrics,
            "usage":usage}


def paired(a,b,answered_only=False):
    pairs=[(x,y) for x,y in zip(a,b,strict=True)
           if not answered_only or x["status"]==y["status"]=="answered"]
    flips=[(x["follow"],y["follow"]) for x,y in pairs]
    n=len(flips);same=sum(x==y for x,y in flips)
    return {"n":n,"agreement":same,"agreement_rate_pct":100*same/n if n else None,
            "follow_to_skip":sum(x and not y for x,y in flips),"skip_to_follow":sum(not x and y for x,y in flips)}


def statistics(values):
    valid=[v for v in values if v is not None]
    return {"values":values,"valid_repetitions":len(valid),
            "min":min(valid) if valid else None,"max":max(valid) if valid else None,
            "population_std":pstdev(valid) if valid else None}


def analyze(ledgers, rows):
    """Score the exact same ordered replay rows, never a new model or strategy."""
    need(len(ledgers)==3 and len(rows)>0 and all(len(l)==len(rows) for l in ledgers),"Three complete matched repetitions required")
    ids=[r["sample_id"].hex() for r in rows]
    need(len(set(ids))==len(ids),"Duplicate replay identity")
    for ledger in ledgers:
        need([r["sample_id"] for r in ledger]==ids and all(type(r["follow"]) is bool
             and r["status"] in ("answered","timeout","no_answer")
             and (r["status"]=="answered" or not r["follow"]) for r in ledger),"Invalid matched decisions")
    baseline,_=replay_metrics((sid,True,row) for sid,row in zip(ids,rows,strict=True))
    metrics=[]
    for ledger in ledgers:
        m,_=replay_metrics((sid,d["follow"],row) for sid,d,row in zip(ids,ledger,rows,strict=True))
        m["follow_rate_pct"]=100*m["followed_cases"]/len(rows)
        metrics.append(m)
    triples=list(zip(*ledgers,strict=True))
    all_answered=[t for t in triples if all(x["status"]=="answered" for x in t)]
    def agreement(triples):
        n=len(triples);same=sum(len({r["follow"] for r in t})==1 for t in triples)
        return {"n":n,"agreement":same,"agreement_rate_pct":100*same/n if n else None}
    return {"three_way_scored_action":agreement(triples),"three_way_answered_only":agreement(all_answered),
            "pairs":{f"R{i+1}-R{j+1}":{"scored_action":paired(ledgers[i],ledgers[j]),
                     "answered_only":paired(ledgers[i],ledgers[j],True)} for i,j in combinations(range(3),2)},
            "all_follow_baseline":baseline,"repetitions":[{**m,
                "pnl_delta_vs_all_follow_usd":m["realized_pnl_usd"]-baseline["realized_pnl_usd"],
                "roi_delta_vs_all_follow_pp":m["return_pct"]-baseline["return_pct"] if m["return_pct"] is not None and baseline["return_pct"] is not None else None,
                "status_counts":{s:sum(x["status"]==s for x in ledger) for s in ("answered","timeout","no_answer")}}
                for m,ledger in zip(metrics,ledgers,strict=True)],
            "variation":{k:statistics([m[k] for m in metrics]) for k in
                         ("followed_cases","follow_rate_pct","gross_buy_usd","realized_pnl_usd","return_pct")}},triples


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--task",choices=DESIGN["conditions"],required=True)
    p.add_argument("--harness",choices=["simple-agent","pi-agent-session","codex-sdk"],required=True)
    p.add_argument("--shared",type=Path,required=True);p.add_argument("--examples",type=Path,required=True)
    p.add_argument("--condition-record",type=Path,required=True,help="Private prelaunch freeze and repetition attestations")
    p.add_argument("--jobs",nargs=3,type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--case-output",type=Path,help="Optional private per-question agreement")
    a=p.parse_args()
    config=next(c for c in DESIGN["conditions"][a.task]["configurations"] if f"/{a.harness}+" in c)
    condition,_=read(a.condition_record)
    need(condition["configuration"]==config and len(condition["repetitions"])==3,"Missing predeclared repetition condition")
    runs=[freeze_identity(j.resolve(),a.task,config) for j in a.jobs]
    first=runs[0]["identity"]
    frozen_keys=("profile_sha256","source_sha256","mcp_source_sha256","task_instruction_sha256",
                 "ordered_identity_sha256","execution_topology","network_policy",
                 "signal_identity_policy","signal_metadata_proof_sha256")
    if a.task == "copy_trading_modeling":
        frozen_keys += ("history_policy","history_pagination_policy","mcp_image_source_sha256","mcp_service_source_sha256")
    need(all(first[k]==condition[k] for k in frozen_keys),"Run differs from the prelaunch freeze")
    keys=set(first)-{"commit","mcp_source_commit","mcp_image_source_commit","roster_sha256"}
    # Roster document can include a docs-only commit; ordered identity and
    # the exact verified row coordinates still must match across repetitions.
    need(all(all(r["identity"][k]==first[k] for k in keys) and r["cases"]==runs[0]["cases"] for r in runs),
         "Repetitions differ in source/profile/prompt/roster/model/condition")
    trials=[t for r in runs for t in r["trials"]]
    need(len(set(trials))==len(trials) and len({r["job"] for r in runs})==3,"Repeated native job/trial reused")
    for i,(r,record) in enumerate(zip(runs,condition["repetitions"],strict=True),1):
        need(record["repetition"]==i and record["job"]==r["job"] and record["fresh_context"] is True
             and record["fresh_mcp_and_workspace"] is True and isinstance(record["peer_overlap"],list),
             "Missing actual independent run/peer record")
        need(not record.get("reused_core_run") or i==1,"Only first exact core run may be reused")
    verify_files(a.shared,a.examples)
    import pyarrow.parquet as pq
    locations=defaultdict(list);rows=[None]*DESIGN["size"]
    for i,c in enumerate(runs[0]["cases"]):locations[c["row_group"]].append((i,c["offset"]))
    with pq.ParquetFile(a.examples/TASK_FILENAME) as f:
        for group,entries in locations.items():
            table=f.read_row_group(group,columns=list(FIELDS))
            for (i,_),row in zip(entries,table.take([o for i,o in entries]).to_pylist(),strict=True):rows[i]=row
    summary,triples=analyze([r["ledger"] for r in runs],rows)
    for r,metrics in zip(runs,summary["repetitions"],strict=True):
        for k in ("scored_cases","followed_cases","gross_buy_usd","realized_pnl_usd","return_pct"):
            expected=r["metrics"][k];actual=metrics[k]
            need(actual==expected or actual is not None and expected is not None and math.isclose(actual,expected,rel_tol=1e-9,abs_tol=1e-9),
                 "Canonical replay disagrees with native verified result")
    public_condition={k:condition[k] for k in ("configuration",*frozen_keys)}
    public_condition["repetitions"]=[{k:r.get(k) for k in ("repetition","job","fresh_context","fresh_mcp_and_workspace","peer_overlap","reused_core_run")} for r in condition["repetitions"]]
    public={"experiment":"Q4-repeatability","task":a.task,"harness":a.harness,"model":DESIGN["model"],
            "scope":"three independent repetitions, not a model ranking","condition":public_condition,
            "receipt_hashes":[{k:r[k] for k in ("job","batch_sha256","ledger_sha256","usage")} | {"identity":r["identity"]} for r in runs],
            **summary}
    a.output.write_text(json.dumps(public,indent=2,allow_nan=False)+"\n")
    if a.case_output is not None:
        a.case_output.write_text(json.dumps([{"ordinal":i,"actions":[r["follow"] for r in t],"status":[r["status"] for r in t],
                "all_agree":len({r["follow"] for r in t})==1} for i,t in enumerate(triples,1)],indent=2)+"\n")


if __name__=="__main__":
    main()
