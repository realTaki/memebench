"""Analyze completed, matched native P&L Harbor experiments (no inference).

Historical results retain their original pinned scripts and reports. This entry
accepts direct-native v5 ZeroShot seed-42/N200 and v6 Modeling seed-42/N500
cohorts, never pools their distinct rosters or historical Modeling N200.
The canonical replay remains primary.
"""
import argparse
from datetime import datetime
from statistics import median
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE / "Q1-mcp-ablation"))
import pyarrow.parquet as pq

from paired import paired_summary
from experiments.native_entry import (MODELING_N, MODELING_FIT_SECONDS, MODELING_PROMPT_SHA,
                                      MODELING_ORDERED_SHA, MODELING_CUTOFF, MODELING_RELEASE_QUALIFIED,
                                      MODELING_DATASET_VERSION, MODELING_SIGNAL_POLICY, MODELING_SIGNAL_PROOF_SHA,
                                      MODELING_V2_RECEIPT_PATH, MODELING_MIN_SOURCE)
from tasks._harbor.meter import identity_evidence, summarize
from tasks.copy_trading_zeroshot.inputs import TASK_FILENAME
from tasks.copy_trading_zeroshot.evaluation_identity import evaluator_identity
from tasks.copy_trading_zeroshot.harbor_batch import reconcile_trial, participant_receipt
from tasks.copy_trading_zeroshot.release import COHORTS, dataset_identity, receipt, verify_files
from tasks.copy_trading_zeroshot.score_run import FIELDS, PREDICTION, SCORING, load_json, replay_metrics

PROTOCOL = "local-query-artifact-native-direct-pnl-v5"
PROMPT_VERSION = "paper-aligned-copy-pnl-v5-zeroshot-initial-metadata"
PROMPT_SHA = "0e1c13073630b40771a4c1a2c69f49a6a7363e99f1a26b85c1f1a75b3e01969b"
NETWORK_POLICY = "native-provider-ipv4-https-and-mcp"
MODELING_PROTOCOL = "local-query-artifact-native-direct-pnl-v6-modeling-dynamic-t"
MODELING_PROMPT_VERSION = "paper-aligned-copy-pnl-v6-modeling-dynamic-t"
MODELING_HISTORY_POLICY = "progressive-asof-current-signal-v1"
MODELING_PAGINATION_POLICY = "asof-time-ordered-keyset-v1"
MODELING_TEMPLATE_SHA = "4ead0aa9a2c0d3d9e5c41e567eb7867be1e00bbfb534d69578d1cc3bdb062696"
MODELING_PROJECTION_PATH = "tasks/copy_trading_modeling/evidence_projection.py"
MODELING_PROJECTION_SHA = "b46cc649edc8e5d21759d9ed5b026533d7d751c0a443152a16cecd1ac634d0c9"
PROMPT_PATH = "tasks/copy_trading_zeroshot/harbor/instruction.md"
PROJECTION_PATH = "tasks/copy_trading_zeroshot/mcp/evidence_projection.py"
PROJECTION_SHA = "66092fee3b848af9b48dace8d5802493e4d526abf637d53e3244690f5b40e651"
QUEUE_SHA = COHORTS[200][1]
N = 200
MEASURES = ("follow_rate_pct", "gross_buy_usd", "realized_pnl_usd", "return_pct")
STATUSES = ("answered", "timeout", "no_answer")
PROJECTION_FIELDS = ("evidence_projection", "evidence_projection_sha256")
PROMPT_FIELDS = ("task_instruction_version", "task_instruction_sha256")
SIGNAL_FIELDS = ("signal_identity_policy", "signal_metadata_proof_sha256")
SIGNAL_IDENTITY_POLICY = "launch-tx-initial-metadata-before-signal-v1"
SIGNAL_PROOF_PATH = "datasets/launches/launch_identity_supplement.json"
SIGNAL_PROOF_SHA = "4970d914091f5c98440f15f846e1f11414a90fcf9ef2821798d373e3a161f891"
LUNA, SOL, ASTRA = "gpt-6-luna", "gpt-6.2-sol", "gpt-6.3-astra"
SIMPLE, PI, CODEX = "simple-agent", "pi-agent-session", "codex-sdk"
TERRA = "gpt-6.1-terra"
MODEL_LABEL = {LUNA:"GPT-6-Luna",TERRA:"GPT-6.1-Terra",SOL:"GPT-6.2-Sol",ASTRA:"GPT-6.3-Astra"}
# Complete direct-native GPT benchmark matrices, distinct from the fixed
# experimental contrast arms below. Each result still checks its own pinned
# task/model/harness configuration and actual runtime evidence.
NATIVE_BASELINE_ARMS = {f"{harness}+{model}":(harness,model,"full")
                        for harness in (SIMPLE,PI,CODEX) for model in MODEL_LABEL}
MODELING_ARMS = {(harness if model==LUNA else f"{harness}+{model}"):(harness,model)
                 for harness,model,_ in NATIVE_BASELINE_ARMS.values()}
ARMS = {
    "full": (SIMPLE, LUNA, "full"),
    "no-name-symbol": (SIMPLE, LUNA, "no-name-symbol"),
    "no-comments": (SIMPLE, LUNA, "no-comments"),
    "no-derived-finance": (SIMPLE, LUNA, "no-derived-finance"),
    "no-basic-metadata": (SIMPLE, LUNA, "no-basic-metadata"),
    "pi": (PI, LUNA, "full"),
    "codex": (CODEX, LUNA, "full"),
    "sol": (SIMPLE, SOL, "full"),
    "astra": (SIMPLE, ASTRA, "full"),
}
QUESTIONS = {"Q1":tuple(ARMS)[:5], "Q2":("full","pi","codex"), "Q3":("full","sol","astra")}
# Separate prospective Luna Q1 panels. The original QUESTIONS/ARMS remain
# unchanged; only explicit native receipt validation accepts these arm names.
Q1_EXTENSION_ARMS = {
    f"{label}-zeroshot-{projection}": (harness,LUNA,projection)
    for label,harness in (("pi",PI),("codex",CODEX))
    for projection in ("full","no-name-symbol","no-comments","no-derived-finance","no-basic-metadata")
}



def require(ok, message):
    if not ok: raise ValueError(message)


def hash_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    raw = path.read_bytes()
    return load_json(raw), hash_bytes(raw)


def git_blob(commit, path, *, required=True):
    # Commit and path identify a published tracked source, not a private file.
    require(isinstance(commit,str) and len(commit)==40 and all(c in "0123456789abcdef" for c in commit),
            "Invalid source commit")
    try:
        return subprocess.check_output(["git","show",f"{commit}:{path}"],cwd=ROOT,stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        if required: raise ValueError("Pinned source not available") from None
        return None


def pick(doc, fields):
    return tuple(doc.get(k) for k in fields)


def source_profile(commit, harness, model, projection, prompt, projection_digest):
    config_path=f"benchmarks/copy_trading_zeroshot/{harness}+{MODEL_LABEL[model]}-Medium/config.json"
    config_bytes=git_blob(commit,config_path)
    cfg=load_json(config_bytes)
    require((cfg["harness"],cfg["model"],cfg["reasoning_effort"])==(harness,model,"medium"),
            "Pinned benchmark configuration differs")
    require(prompt==(PROMPT_VERSION,PROMPT_SHA) and hash_bytes(git_blob(commit,PROMPT_PATH))==prompt[1],
            "Pinned task prompt differs")
    pure=git_blob(commit,PROJECTION_PATH)
    require(projection_digest==PROJECTION_SHA and hash_bytes(pure)==projection_digest,
            "Pinned evidence projection source differs or is missing")
    return config_path,hash_bytes(config_bytes)


def signal_identity_proof(commit, fields):
    policy,digest=fields
    require(policy==SIGNAL_IDENTITY_POLICY and digest==SIGNAL_PROOF_SHA,"Missing or invalid initial signal metadata proof")
    require(hash_bytes(git_blob(commit,SIGNAL_PROOF_PATH))==digest,
            "Initial signal metadata proof differs from pinned source")
    return dict(zip(SIGNAL_FIELDS,fields))


def modeling_signal_identity_proof(commit, fields):
    policy,digest=fields
    require((policy,digest)==(MODELING_SIGNAL_POLICY,MODELING_SIGNAL_PROOF_SHA),
            "Modeling must use official V2 per-example metadata proof")
    evidence=load_json(git_blob(commit,MODELING_V2_RECEIPT_PATH))
    require(evidence["dataset"]==dataset_identity(task_version=MODELING_DATASET_VERSION)["task"]["ref"]
            and evidence["version"]==MODELING_DATASET_VERSION and evidence["status"]=="ready"
            and len(evidence["files"])==1 and evidence["files"][0]["name"]=="examples.parquet"
            and evidence["files"][0]["sha256_full_download"]==digest
            and evidence["files"][0]["schema_equal_to_verified_local_candidate"] is True
            and evidence["build_manifest"]["original_values_verified"] is True
            and evidence["build_manifest"]["identity_policy"]=="examples-verified-initial-creation-v2",
            "Official V2 task-data release receipt differs from the pinned run")
    return dict(zip(SIGNAL_FIELDS,fields))


def load_replay(examples,cases):
    """Canonical row coordinates; never substitute a different cohort."""
    file=pq.ParquetFile(examples/TASK_FILENAME)
    groups=defaultdict(list)
    for i,case in enumerate(cases):
        g,o=case["row_group"],case["offset"]
        require(type(g) is int and 0<=g<file.num_row_groups and type(o) is int
                and 0<=o<file.metadata.row_group(g).num_rows,"Invalid issued row coordinate")
        groups[g].append((i,o,case["sample_id"]))
    rows=[None]*len(cases)
    for g,group in groups.items():
        table=file.read_row_group(g,columns=[*FIELDS,"token_address","is_paper_sample","wallet_prior_tokens"],use_threads=False)
        for (i,_,sid),row in zip(group,table.take([x[1] for x in group]).to_pylist(),strict=True):
            require(row["sample_id"].hex()==sid and row["is_paper_sample"] is True
                    and row["wallet_prior_tokens"]>=16,"Pinned paper cohort row mismatch")
            rows[i]=row
    return rows


def source_jobs(job):
    sources=[job]
    resume=job/"private/resume.json"
    if resume.is_file():
        doc,_=read(resume)
        sources.extend(Path(p).resolve(strict=True) for p in doc["prior_jobs"])
    require(len({p.name for p in sources})==len(sources),"Ambiguous native recovery chain")
    return {p.name:p for p in sources}


def seconds(phase):
    if not isinstance(phase,dict) or not phase.get("started_at") or not phase.get("finished_at"):
        return None
    start,end=(datetime.fromisoformat(phase[k].replace("Z","+00:00")) for k in ("started_at","finished_at"))
    value=(end-start).total_seconds()
    require(math.isfinite(value) and value>=0,"Invalid native Agent phase duration")
    return value


def time_statistics(values):
    observed=[v for v in values if v is not None]
    return {"attempts":len(values),"observed":len(observed),"missing":len(values)-len(observed),
            "seconds_observed":math.fsum(observed) if observed else None,
            "mean_seconds_observed":math.fsum(observed)/len(observed) if observed else None,
            "median_seconds_observed":median(observed) if observed else None}


def meter_paths(folders):
    return [p for f in folders if (p:=f/"artifacts/evidence/provider.jsonl").is_file()]


def usage_report(folders):
    paths=meter_paths(folders)
    return {"attempts":len(folders),"meter_files_present":len(paths),"meter_files_missing":len(folders)-len(paths),
            "usage":summarize(paths) if paths else None}


def compaction_report(folders,harness):
    """Do not guess absent native counts or double-add summary token receipts."""
    counts={"compaction_start":[],"compaction_completed":[]}
    simple_events={"completed":0,"failed":0};simple_logs=0
    for folder in folders:
        infer=folder/"agent/inference.json"
        if infer.is_file():
            events=read(infer)[0].get("native_events",{})
            if isinstance(events,dict):
                for k in counts:
                    v=events.get(k)
                    if type(v) is int and v>=0:counts[k].append(v)
        if harness==SIMPLE:
            meter=folder/"artifacts/evidence/provider.jsonl"
            if meter.is_file():
                simple_logs+=1
                for line in meter.read_text().splitlines():
                    event=load_json(line)
                    if event.get("event")=="context.compaction" and event.get("status") in simple_events:
                        simple_events[event["status"]]+=1
    result={"attempts":len(folders),"native_event_counts":{k:{"attempts_reported":len(v),
                "observed_count":sum(v) if v else None} for k,v in counts.items()}}
    if harness==SIMPLE:
        result["simple_context_events"]={"meter_files_present":simple_logs,
             "observed_completed":simple_events["completed"] if simple_logs else None,
             "observed_failed":simple_events["failed"] if simple_logs else None}
    return result


def attempt_report(job,selected,ledger,harness):
    """Selected native phase times vs consumed attempts, including failed runs."""
    folders=[folder for source in source_jobs(job).values() for folder in source.glob("case-*__*") if folder.is_dir()]
    # Raw results identify launched trials. A missing native result in a
    # directory with a provider meter may be a consumed interrupted attempt.
    attempts=[p for p in folders if (p/"result.json").is_file() or (p/"artifacts/evidence/provider.jsonl").is_file()]
    def duration(folder):
        p=folder/"result.json"
        return seconds(read(p)[0].get("agent_execution")) if p.is_file() else None
    answered=[f for f,r in zip(selected,ledger,strict=True) if r["status"]=="answered"]
    selected_stats=time_statistics([duration(f) for f in selected])
    all_stats=time_statistics([duration(f) for f in attempts])
    require(len(selected)==len(ledger) and selected_stats["missing"]==0,"Selected Agent phase timing missing")
    require(set(selected).issubset(attempts),"Native attempt receipt missing")
    return {"time_scope":"Native Agent execution phase only; excludes setup and verifier.",
            "selected_time_per_task_seconds":selected_stats["seconds_observed"]/len(ledger),
            "selected_all_scored_agent_phase":selected_stats,
            "answered_only_agent_phase":time_statistics([duration(f) for f in answered]),
            "answered_only_submission_latency":time_statistics([r["seconds"] for r in ledger if r["status"]=="answered"]),
            "all_consumed_attempt_agent_phase":all_stats,
            "all_consumed_agent_seconds_per_scored_task":all_stats["seconds_observed"]/len(ledger)
                if all_stats["seconds_observed"] is not None and all_stats["missing"]==0 else None,
            "all_consumed_time_coverage":"Observed phase durations; interrupted attempts may lack end times.",
            "selected_all_scored_usage":usage_report(selected),"answered_only_usage":usage_report(answered),
            "all_consumed_attempt_usage":usage_report(attempts),
            "selected_compaction":compaction_report(selected,harness),
            "all_consumed_compaction":compaction_report(attempts,harness)}


def network_receipt(source,plan,cfg):
    require(plan.get("network_policy")==NETWORK_POLICY,"Native network policy not pinned")
    doc,digest=read(source/"private/mcp-evidence/egress.json")
    hosts=cfg.get("provider_hosts")
    require(isinstance(hosts,list) and len(hosts)>0 and sorted(doc["provider_https_ipv4"])==sorted(hosts)
            and doc["ipv6"] is False and doc["mcp"]=="same_bridge" and doc["other_web"]=="reject"
            and doc["host_services"]=="reject","Network receipt differs from native configuration")
    return {"network_policy":plan["network_policy"],"provider_hosts":hosts,"egress_sha256":digest,
            "external_dns":doc["external_dns"],"scope":doc["scope"],
            "execution_topology":plan.get("execution_topology","job-scoped-mcp")}


def verify_case_artifacts(job,summary,ledger,expected_roster_hash,prompt,projection,projection_digest,signal_fields,
                          *,harness,model):
    """Check the reconciler's selected evidence and native prompt receipts."""
    sources=source_jobs(job)
    plans={};selected=[];networks=[]
    for detail,row in zip(summary["cases"],ledger,strict=True):
        require(detail["item"]==row["item"] and detail["status"]==row["status"],
                "Reconciled case receipt order differs")
        source=sources[detail["job"]]
        if source not in plans:
            plan,_=read(source/"batch-plan.json")
            require(plan["evaluation_protocol"]==PROTOCOL and pick(plan,PROMPT_FIELDS)==prompt
                    and (plan["seed"],plan["size"],plan["paper_sample"])==(42,N,True)
                    and plan["queue_sha256"]==QUEUE_SHA and plan["roster_sha256"]==expected_roster_hash,
                    "Recovery source does not match cohort/prompt")
            fields=pick(plan,PROJECTION_FIELDS)
            require(fields==(projection,projection_digest),"Recovery source used different evidence")
            require(pick(plan,SIGNAL_FIELDS)==signal_fields,"Recovery source used different initial signal metadata proof")
            signal_identity_proof(plan["commit"],signal_fields)
            config,_=source_profile(plan["commit"],harness,model,projection,prompt,projection_digest)
            cfg=load_json(git_blob(plan["commit"],config))
            net=network_receipt(source,plan,cfg)
            networks.append(net)
            plans[source]=plan
        require(detail["execution_commit"]==plans[source]["commit"],"Case execution commit mismatch")
        matches=[]
        for folder in source.glob(f"case-{row['item']:03d}__*"):
            native=folder/"result.json"
            if native.is_file() and read(native)[0]["id"]==detail["trial_id"]:matches.append(folder)
        require(len(matches)==1,"Selected native trial receipt missing or ambiguous")
        folder=matches[0];selected.append(folder)
        ev,ev_hash=read(folder/"artifacts/evidence/result.json")
        require(ev_hash==detail["evidence_sha256"] and ev["item"]==row["item"]
                and ev["sample_id"]==row["sample_id"] and ev["release"]==row["release"]
                and ev["roster_sha256"]==expected_roster_hash and ev["synthetic"] is False,
                "MCP selected evidence differs")
        require(pick(ev,PROJECTION_FIELDS)==(projection,projection_digest),
                "Selected evidence used another projection")
        require(pick(ev,SIGNAL_FIELDS)==signal_fields,"Selected evidence used different initial signal metadata proof")
        native_prompt,_=read(folder/"agent/task-instruction.json")
        require(pick(native_prompt,PROMPT_FIELDS)==prompt,"Actual trial prompt receipt differs")
        trial,_=read(folder/"result.json")
        recreated=reconcile_trial(trial,ev,timeout=300,expected=row,synthetic=False,
                                  participant_no_answer=participant_receipt(folder,harness=harness,model=model,block_policy=plans[source].get("provider_block_policy")))
        require(all(row.get(k)==v for k,v in recreated.items()),"Selected ledger differs from native trial replay")
        if row["status"]=="answered":
            inference,_=read(folder/"agent/inference.json")
            require(inference.get("task_instruction_sha256")==prompt[1] and ev["status"]=="submitted"
                    and type(ev["follow"]) is bool and ev["follow"]==row["follow"],
                    "Answered trial does not bind actual prompt and submitted decision")
    return selected,networks


def load_arm(name,job):
    harness,model,projection=(ARMS[name] if name in ARMS else Q1_EXTENSION_ARMS[name] if name in Q1_EXTENSION_ARMS else NATIVE_BASELINE_ARMS[name])
    plan,plan_sha=read(job/"batch-plan.json")
    summary,batch_sha=read(job/"batch-result.json")
    ledger,ledger_sha=read(job/"private/decisions.json")
    roster,roster_sha=read(job/"private/roster.json")
    agg,agg_sha=read(job/"aggregate.json")
    sysmeta=agg["system"]
    for doc in (plan,summary,sysmeta):
        require(doc["evaluation_protocol"]==PROTOCOL,"Not the new direct P&L protocol")
    prompt=pick(plan,PROMPT_FIELDS)
    require(prompt==pick(summary,PROMPT_FIELDS)==pick(sysmeta,PROMPT_FIELDS)==(PROMPT_VERSION,PROMPT_SHA),
            "Prompt lineage differs")
    fields=pick(plan,PROJECTION_FIELDS)
    require(fields==pick(summary,PROJECTION_FIELDS)==pick(sysmeta,PROJECTION_FIELDS),
            "Evidence projection lineage differs")
    projection_digest=fields[1]
    require(fields==(projection,projection_digest) and projection_digest is not None,
            "Experiment arm/actual projection mismatch")
    signal_fields=pick(plan,SIGNAL_FIELDS)
    require(signal_fields==pick(summary,SIGNAL_FIELDS)==pick(sysmeta,SIGNAL_FIELDS),"Initial signal metadata lineage differs")
    signal_proof=signal_identity_proof(plan["commit"],signal_fields)
    config,config_sha=source_profile(plan["commit"],harness,model,projection,prompt,projection_digest)
    require(agg["configuration"]=={"path":config,"sha256":config_sha}
            and agg["code_commit"]==plan["commit"],"Aggregate source/config differs")
    require(sysmeta["harness"]==harness and sysmeta["requested_model"]==model
            and sysmeta["provider"]=="openai-codex" and sysmeta["reasoning_effort"]=="medium"
            and sysmeta["auth_mode"]=="subscription_oauth","Incorrect requested/native arm")
    try:observed=identity_evidence(summary["provider_usage"],harness,model)
    except ValueError:
        from tasks._harbor.provider_block import POLICY
        if (plan.get("provider_block_policy")!=POLICY or not all(r.get("no_answer_reason")=="provider_blocked" for r in ledger)
                or summary["provider_usage"].get("models") or summary["provider_usage"].get("native_turns_completed",0)):
            raise
        observed=None
    require(sysmeta["returned_model"]==observed,"Native provider identity receipt differs")
    native,_=read(job/"native-job-input.json")
    a=native["agents"]
    require(len(a)==1 and a[0]["model_name"]==model and a[0]["kwargs"]["harness"]==harness
            and pick(a[0]["kwargs"],PROMPT_FIELDS)==prompt and native["n_concurrent_trials"]==1
            and native["n_attempts"]==1,"Harbor run entry differs")
    require(plan["official_cohort"] is True and plan["synthetic"] is False
            and (plan["seed"],plan["size"],plan["paper_sample"])==(42,N,True)
            and plan["queue_sha256"]==QUEUE_SHA and plan["roster_sha256"]==roster_sha
            and summary["synthetic"] is False and summary["official_cohort"] is True
            and (summary["seed"],summary["size"],summary["scored_cases"])==(42,N,N)
            and summary["ledger_sha256"]==ledger_sha,"Incomplete or nonofficial native cohort")
    require(agg["task"]=="copy_trading" and agg["dataset"]==dataset_identity()
            and agg["queue"]=={"seed":42,"count":N,"paper_only":True}
            and agg["protocol"]=={"prediction":PREDICTION,"scoring":SCORING,"web_search":False,"point_in_time_tools":True}
            and agg["metrics"]==summary["metrics"],"Canonical aggregate differs")
    require(roster["schema"]=="memebench-zeroshot-roster-v1" and roster["dataset"]==dataset_identity()
            and (roster["seed"],roster["size"],roster["paper_only"])==(42,N,True)
            and roster["queue_sha256"]==QUEUE_SHA
            and roster["release"]==receipt(roster["commit"],N),"Roster provenance differs")
    cases=roster["cases"]
    ids=[c["sample_id"] for c in cases]
    require(len(cases)==len(ledger)==len(summary["cases"])==len(set(ids))==N
            and hash_bytes("".join(s+"\n" for s in ids).encode())==QUEUE_SHA,"Incorrect ordered paper cohort")
    for i,(case,row) in enumerate(zip(cases,ledger,strict=True),1):
        require(case["item"]==row["item"]==i and case["sample_id"]==row["sample_id"]
                and row["release"]==roster["release"] and row["status"] in STATUSES
                and type(row["follow"]) is bool and (row["status"]=="answered" or row["follow"] is False)
                and 0<=row["seconds"]<=300 and row["auth_mode"]=="subscription_oauth",
                "Unresolved or invalid selected decision")
    status_counts={s:sum(row["status"]==s for row in ledger) for s in STATUSES}
    require(summary["status_counts"]==status_counts,"Native status counts differ")
    block_policy=plan.get("provider_block_policy")
    if block_policy is not None:
        from tasks._harbor.provider_block import POLICY
        require(block_policy==summary.get("provider_block_policy")==POLICY,"Provider block outcome policy differs")
        blocked=[r["item"] for r in ledger if r.get("no_answer_reason")=="provider_blocked"]
        require(summary.get("provider_blocked")=={"count":len(blocked),"ordinals":blocked,"score_treatment":"no_answer_zero_trade"},"Provider block counts differ")
    else:require(not any(r.get("no_answer_reason")=="provider_blocked" for r in ledger),"Historical outcome policy cannot contain new provider blocks")
    selected,network=verify_case_artifacts(job,summary,ledger,roster_sha,prompt,projection,projection_digest,signal_fields,
                          harness=harness,model=model)
    cfg=load_json(git_blob(plan["commit"],config))
    telemetry=attempt_report(job,selected,ledger,harness)
    return {"cases":cases,"ledger":ledger,"metrics":agg["metrics"],"status_counts":status_counts,"observations":telemetry,
            **({"provider_blocked":summary["provider_blocked"],"provider_block_policy":block_policy} if block_policy is not None else {}),
            "provenance":{"batch_sha256":batch_sha,"ledger_sha256":ledger_sha,"roster_sha256":roster_sha,
                          "plan_sha256":plan_sha,"aggregate_sha256":agg_sha,
                          "code_commit":agg["code_commit"],"configuration":agg["configuration"],
                          "task_instruction_version":prompt[0],"task_instruction_sha256":prompt[1],
                          "evaluation_protocol":PROTOCOL,"evidence_projection":projection,
                          "evidence_projection_sha256":projection_digest,
                          **signal_proof,
                          "runtime_configuration":{k:cfg[k] for k in ("provider_hosts","context_window_tokens","context_reserve_tokens") if k in cfg},
                          "native_network_receipts":network,"harness":harness,"harness_version":sysmeta["harness_version"],
                          "model":model,"returned_model":observed,
                          "server_revision":sysmeta.get("server_revision"),"auth_mode":"subscription_oauth",
                          "provider_usage":summary["provider_usage"],
                          "infrastructure_attempt_count":len(summary.get("invalidated_infrastructure_attempts",[])),
                          "infrastructure_attempt_usage":summary.get("infrastructure_attempt_usage"),
                          "execution_commits":sorted({d["execution_commit"] for d in summary["cases"]})}}


def score_subset(cases,votes,rows,indices):
    if not indices: return None
    metrics,replay=replay_metrics([(cases[i]["sample_id"],votes[i],rows[i]) for i in indices])
    return {**metrics,"follow_rate_pct":100*metrics["followed_cases"]/metrics["scored_cases"]}


def difference(a,b):
    if a is None or b is None:return None
    return {k:b[k]-a[k] if None not in (a[k],b[k]) else None for k in MEASURES}


def paired_analysis(cases,rows,a,b):
    """Primary always all cases; influence calculations never alter its denominator."""
    v1=[r["follow"] for r in a];v2=[r["follow"] for r in b]
    indices=list(range(len(cases)))
    metrics1,replay=replay_metrics([(c["sample_id"],v,r) for c,v,r in zip(cases,v1,rows,strict=True)])
    metrics2,_=replay_metrics([(c["sample_id"],v,r) for c,v,r in zip(cases,v2,rows,strict=True)])
    m1={**metrics1,"follow_rate_pct":100*metrics1["followed_cases"]/len(cases)}
    m2={**metrics2,"follow_rate_pct":100*metrics2["followed_cases"]/len(cases)}
    contrib=[(int(y)-int(x))*r["if_follow_pnl_usd"] for x,y,r in zip(v1,v2,replay,strict=True)]
    delta=difference(m1,m2)
    require(math.isclose(math.fsum(contrib),delta["realized_pnl_usd"],rel_tol=1e-10,abs_tol=1e-9),
            "Paired realized P&L contributions do not reconcile")
    influenced=sorted((i for i in indices if v1[i]!=v2[i]),key=lambda i:(-abs(contrib[i]),i))
    nonanswers={i for i in indices if a[i]["status"]!="answered" or b[i]["status"]!="answered"}
    def sensitivity(omitted):
        keep=[i for i in indices if i not in omitted]
        x=score_subset(cases,v1,rows,keep);y=score_subset(cases,v2,rows,keep)
        return {"omitted_count":len(omitted),"retained_count":len(keep),
                "first":x,"second":y,"delta":difference(x,y)}
    return {"first":m1,"second":m2,"delta":delta,
            "paired_flips":{"follow_to_skip":sum(x and not y for x,y in zip(v1,v2,strict=True)),
                            "skip_to_follow":sum(not x and y for x,y in zip(v1,v2,strict=True))},
            "status_pairs":dict(Counter(f"{x['status']}->{y['status']}" for x,y in zip(a,b,strict=True))),
            "uncertainty":paired_summary([r["token_address"] for r in rows],v1,v2,replay),
            "influence":{"top_absolute_pnl_flips":[{"ordinal":cases[i]["item"],
                "delta_pnl_usd":contrib[i],"first_follow":v1[i],"second_follow":v2[i],
                "first_status":a[i]["status"],"second_status":b[i]["status"]} for i in influenced[:2]],
                "exclude_top1_descriptive":sensitivity(set(influenced[:1])),
                "exclude_top2_descriptive":sensitivity(set(influenced[:2])),
                "answered_by_both_descriptive":sensitivity(nonanswers),
                "scope":"Post-hoc sensitivity only. Primary scores retain every case. A large contribution is not evidence of a bug; investigate decision, data and execution separately."}}


def build_report(question,evidence,rows):
    names=QUESTIONS[question]
    baseline=evidence["full"]
    common=baseline["cases"]
    require(all(evidence[n]["cases"]==common for n in names),"Arms have different ordered sample coordinates")
    prompts={evidence[n]["provenance"]["task_instruction_sha256"] for n in names}
    digests={evidence[n]["provenance"]["evidence_projection_sha256"] for n in names
             if evidence[n]["provenance"]["evidence_projection_sha256"] is not None}
    metadata={pick(evidence[n]["provenance"],SIGNAL_FIELDS) for n in names}
    require(prompts=={PROMPT_SHA} and digests=={PROJECTION_SHA} and metadata=={(SIGNAL_IDENTITY_POLICY,SIGNAL_PROOF_SHA)},
            "Arms have different prompt, evidence projection, or initial signal metadata versions")
    signal_fields=next(iter(metadata))
    require(signal_fields[0]==SIGNAL_IDENTITY_POLICY and signal_fields[1] is not None,"Missing arm metadata proof")
    arms={}
    for name in names:
        e=evidence[name]
        metrics=score_subset(common,[r["follow"] for r in e["ledger"]],rows,list(range(len(common))))
        require(all(metrics[k]==e["metrics"][k] for k in e["metrics"]),
                "Canonical replay differs from accepted arm aggregate")
        arms[name]={**metrics,"status_counts":e["status_counts"],"observations":e["observations"],"provenance":e["provenance"]}
    pairs=(("full",n) for n in names if n!="full") if question=="Q1" else itertools.combinations(names,2)
    contrasts={f"{b} minus {a}":paired_analysis(common,rows,evidence[a]["ledger"],evidence[b]["ledger"])
               for a,b in pairs}
    return {"experiment":question,"status":"completed-matched-native-direct-pnl",
            "queue":{"seed":42,"count":N,"paper_only":True,"sha256":QUEUE_SHA},
            "dataset":dataset_identity(),"evaluation_protocol":PROTOCOL,
            "task_instruction_version":PROMPT_VERSION,"task_instruction_sha256":next(iter(prompts)),
            "evidence_projection_sha256":next(iter(digests)),**dict(zip(SIGNAL_FIELDS,signal_fields)),"arms":arms,"contrasts":contrasts,
            "all_follow_reference":score_subset(common,[True]*len(common),rows,list(range(len(common)))),
            "primary_endpoint":"total realized simulated USD P&L over all 200 cases",
            "scorer_sha256":hash_bytes((ROOT/"tasks/copy_trading_zeroshot/score_run.py").read_bytes()),
            "analysis_sha256":hash_bytes(Path(__file__).read_bytes()),
            "scope":"No pooling with prior versions; observed model/harness configurations only. Paired mint-cluster intervals measure case-mix, not repeat-run uncertainty; sensitivities do not replace primary scores."}


def modeling_time(receipt):
    """Time/task for persistent Modeling includes fit and live, not just live."""
    fit,live=(receipt[k] for k in ("fit_elapsed_ns","live_elapsed_ns"))
    count=receipt["decisions"]
    require(type(fit) is int and fit>=0 and type(live) is int and live>=0
            and type(count) is int and count>0,"Invalid Modeling phase timing")
    return {"fit_seconds":fit/1e9,"live_seconds":live/1e9,
            "fit_plus_live_seconds":(fit+live)/1e9,"scored_cases":count,
            "time_per_task_seconds":(fit+live)/1e9/count,
            "time_scope":"Actual evaluator fit start through live final submission; excludes setup/verifier."}


def source_commit(value):
    require(isinstance(value,str) and len(value)==40 and all(c in "0123456789abcdef" for c in value),
            "Invalid Modeling source commit")
    return value


def qualified_modeling_source(commit):
    source_commit(commit)
    require(subprocess.run(["git","merge-base","--is-ancestor",MODELING_MIN_SOURCE,commit],cwd=ROOT,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0,
            "Modeling runtime predates the qualified V2 server-owned roster source")


def modeling_overlay_source(commit, directory):
    """Read-only reproduction of the native lane's exact committed archive.
    Verify the materialized task Python files, not a rebuilt image or a live service.
    """
    source_commit(commit)
    entries=subprocess.check_output(["git","ls-tree","-r","-z",commit,"--","tasks/copy_trading_modeling",
              "kaggle-kit/mount.py","kaggle-kit/compatibility/synthetic_cases.py"],cwd=ROOT).split(b"\0")
    names=[]
    for entry in entries:
        if not entry:continue
        mode,name=entry.split(b"\t",1);name=name.decode()
        if not name.endswith((".py",".json")) or "/harbor/" in name or "/agent/" in name:continue
        require(mode.startswith((b"100644 blob ",b"100755 blob ")),"Nonregular Modeling overlay source")
        names.append(name)
    require("tasks/copy_trading_modeling/native_session.py" in names,"Incomplete Modeling overlay")
    for name in names:
        require((directory/name).read_bytes()==git_blob(commit,name),"Materialized Modeling overlay source differs")
    archive=subprocess.check_output(["git","archive","--format=tar",commit,*sorted(names)],cwd=ROOT)
    return hash_bytes(archive)


def mcp_image_source_fingerprint(commit):
    """The declared source fingerprint uses the same input selection as run.py."""
    source_commit(commit)
    paths=["tasks/copy_trading_zeroshot","tasks/copy_trading_modeling","tasks/input_releases.py",
           "kaggle-kit/mount.py","kaggle-kit/compatibility/synthetic_cases.py",
           "tasks/_harbor/serve.py","tasks/_harbor/server_roster.py","tasks/_harbor/Dockerfile","LICENSE",SIGNAL_PROOF_PATH]
    names=subprocess.check_output(["git","ls-tree","-r","--name-only","-z",commit,"--",*paths],cwd=ROOT).decode().split("\0")
    names=[n for n in names if n and "/harbor/" not in n and
           (n.endswith((".py",".json","requirements-mcp.txt","Dockerfile")) or n=="LICENSE")]
    h=hashlib.sha256()
    for name in sorted(names):
        h.update(name.encode()+b"\0"+hashlib.sha256(git_blob(commit,name)).digest())
    return h.hexdigest()


def modeling_source_proof(job,plan):
    qualified_modeling_source(plan["commit"])
    service=plan.get("mcp_source_commit",plan["commit"])
    qualified_modeling_source(service)
    image=source_commit(plan.get("mcp_image_source_commit",service))
    resources,resource_sha=read(job/"resources.json")
    image_id=resources["services"]["mcp-server"]["image_id"]
    require(resources["resource_limits_verified"] is True and isinstance(image_id,str)
            and image_id.startswith("sha256:") and len(image_id)==71
            and all(c in "0123456789abcdef" for c in image_id[7:]),"Modeling MCP image resource receipt missing")
    overlay=None
    if "mcp_image_source_commit" in plan:
        require(resources["host"].get("shared_mcp") is True and plan.get("execution_topology")=="two-agents-shared-mcp",
                "Modeling overlay must belong to the actual shared MCP run")
        require(evaluator_identity(root=ROOT,commit=image)==evaluator_identity(root=ROOT,commit=service),
                "Modeling overlay differs from the shared ZeroShot evaluator")
        lane,_=read(job/"private/mcp-evidence/lane-config.json")
        overlay=modeling_overlay_source(service,job/"private/modeling-mcp-source")
        require(lane.get("MEME_MCP_SERVICE_SOURCE_COMMIT")==service and
                lane.get("MEME_MCP_SERVICE_SOURCE_SHA256")==plan.get("mcp_service_source_sha256")==overlay,
                "Modeling service overlay source receipt differs")
    else:
        require(plan.get("mcp_service_source_sha256") is None,"Unexpected Modeling overlay source receipt")
    return {"service_source_commit":service,"image_source_commit":image,"image_id":image_id,
            "declared_image_build_source_sha256":mcp_image_source_fingerprint(image),
            "service_overlay_sha256":overlay,"resources_sha256":resource_sha}


def modeling_server_roster_proof(job,plan,receipt,roster,roster_sha):
    """Bind the actual MCP startup receipt, never an offline host preflight."""
    admission,digest=read(job/"private/mcp-evidence/roster-admission.json")
    dataset=dataset_identity(task_version=MODELING_DATASET_VERSION)
    expected={"schema":"memebench-server-roster-v1","origin":"mcp-server",
              "task":"copy_trading_modeling","commit":plan["commit"],
              "seed":42,"size":MODELING_N,"paper_sample":True,
              "dataset":dataset,"roster_sha256":roster_sha,
              "ordered_identity_sha256":MODELING_ORDERED_SHA,
              "identity_field":"ordered_identity_sha256"}
    require(admission==expected and roster["canonical_commit"]==plan["commit"]
            and roster["schema"]=="memebench-copy-trading-modeling-seeded-v1"
            and (roster["fit_seconds"],roster["shared_live_seconds"])==(MODELING_FIT_SECONDS,30*MODELING_N)
            and plan.get("dataset")==dataset and plan.get("roster_origin")=="mcp-server"
            and plan.get("server_roster_admission_sha256")==receipt.get("server_roster_admission_sha256")==digest,
            "Missing or mismatched server-owned Modeling roster admission")
    return {"roster_origin":"mcp-server","server_roster_admission_sha256":digest}


def modeling_history_proof(job,plan,receipt,roster):
    require(plan.get("history_policy")==receipt.get("history_policy")==MODELING_HISTORY_POLICY,
            "Retired fixed-cutoff or different Modeling history condition")
    require(plan.get("history_pagination_policy")==receipt.get("history_pagination_policy")==MODELING_PAGINATION_POLICY,
            "Missing or incompatible chronological Modeling pagination policy")
    cases=roster["cases"]
    p=job/"private/mcp-evidence/accepted-times.jsonl"
    q=job/"private/mcp-evidence/ledger/decisions.jsonl"
    timing_raw=p.read_bytes();ledger_raw=q.read_bytes()
    times=[json.loads(line) for line in timing_raw.splitlines()]
    decisions=[json.loads(line) for line in ledger_raw.splitlines()]
    require(len(cases)==len(times)==len(decisions)==MODELING_N,"Incomplete progressive Modeling evidence")
    ids=[];previous=None
    for ordinal,(case,timing,decision) in enumerate(zip(cases,times,decisions,strict=True),1):
        require((case["ordinal"],timing["ordinal"],decision["ordinal"])==(ordinal,ordinal,ordinal)
                and (timing["history_cutoff"],timing["history_before_block"])==(case["signal_time"],case["signal_block"])
                and type(case["signal_block"]) is int and type(timing["history_before_block"]) is int,
                "Progressive history boundary differs from issued signal")
        sid=bytes.fromhex(decision["sample_id"])
        require(len(sid)==16 and hash_bytes(sid)==case["opaque_id_sha256"] and type(decision["follow"]) is bool,
                "Modeling decision does not match the bound sample/Boolean")
        ids.append(sid)
        issue,durable=timing["issued_ns"],timing["durable_ns"]
        require(type(issue) is int and type(durable) is int and issue<=durable and
                (previous is None or previous<=issue),"Modeling durable acceptance order differs")
        previous=durable
    require(len(set(ids))==MODELING_N and hash_bytes(b"".join(ids))==roster["ordered_identity_sha256"]
            and sum(row["follow"] for row in decisions)==receipt["metrics"]["followed_cases"],
            "Modeling ordered decisions differ from the roster/receipt")
    require((receipt["history_final_cutoff"],receipt["history_final_before_block"])==
            (cases[-1]["signal_time"],cases[-1]["signal_block"]),"Final Modeling history boundary differs")
    return {"history_policy":MODELING_HISTORY_POLICY,"history_pagination_policy":MODELING_PAGINATION_POLICY,
            "verified_signal_boundaries":MODELING_N,
            "final_history_cutoff":receipt["history_final_cutoff"],"final_history_before_block":receipt["history_final_before_block"],
            "accepted_times_sha256":hash_bytes(timing_raw),"ledger_sha256":hash_bytes(ledger_raw)}


def modeling_projection_proof(plan, receipt, source, expected):
    """Current N500 arms, including full, bind explicit plan/receipt/source.

    The earlier unprojected N200 control remains in its pinned historical
    report. It cannot qualify a current N500 comparison or impute an arm.
    """
    a,b=pick(plan,PROJECTION_FIELDS),pick(receipt,PROJECTION_FIELDS)
    require(a==b,"Modeling plan/actual projection mismatch")
    commit=source["service_source_commit"]
    require(a==(expected,MODELING_PROJECTION_SHA),"Incorrect Modeling evidence projection")
    require(hash_bytes(git_blob(commit,MODELING_PROJECTION_PATH))==MODELING_PROJECTION_SHA,
            "Pinned Modeling projection source differs")
    return dict(zip(PROJECTION_FIELDS,a))


# The pre-fix Modeling host parsed the entire merged stdout. A recovered
# bridge diagnostic could spoil the last genuine completion receipt. Review
# only this exact known source/class; no original Harbor file is rewritten.
_MODELING_MERGED_REVIEW_SOURCE = {
    "tasks/_harbor/harbor_agent.py":"3e63743be166883dd7df66de8c5e8ec6f76abe2508642864c9863fc83f442df9",
    "tasks/copy_trading_modeling/agent/run.mjs":"dcb313ffab38870becb544f7918b1e150e5ace3c57beab37cb939777611ea019",
    "tasks/copy_trading_modeling/agent/common.mjs":"aabb61390085357e08756125ee7a58d4324bcfd4f0de7884b6b4eb55a28c2f45",
}
_MODELING_COMPLETION_REVIEW="private/reviewed-modeling-completion.json"
_MODELING_REVIEW_DIR="private/completion-reconciliation"

def reviewed_modeling_completion(job,plan,harness,model):
    """Verify a separate offline post-completion review, never a native success."""
    import re
    from tasks._harbor.resources import verified
    connection_kinds={"ReadError","WriteError","ConnectError","CloseError","RemoteProtocolError",
        "ReadTimeout","WriteTimeout","ConnectTimeout","EndOfStream","BrokenResourceError",
        "ClosedResourceError","BrokenPipeError","ConnectionResetError","ConnectionError"}
    review,review_sha=read(job/_MODELING_COMPLETION_REVIEW)
    require(review.get("schema")=="memebench-modeling-postcompletion-review-v1"
            and review.get("reason")=="completed_evaluator_merged_diagnostic_host_receipt_failure"
            and review.get("original_harbor_status")=="STOP" and review.get("native_final_stdout_available") is False
            and review.get("native_verifier_available") is False
            and review.get("model_calls")==0
            and harness==SIMPLE,"Unknown reviewed Modeling completion class")
    require(all(hash_bytes(git_blob(plan["commit"],p))==digest for p,digest in _MODELING_MERGED_REVIEW_SOURCE.items()),
            "Original source differs from the exact reviewed merged-receipt fault")
    name=review.get("trial","")
    require(re.fullmatch(r"harbor__[A-Za-z0-9]+",name) is not None,"Invalid original Modeling trial")
    folder=job/name
    report_dir=job/_MODELING_REVIEW_DIR
    listed={
        "batch-plan.json","result.json","resources.json","native-job-input.json",
        "private/session.jsonl","private/roster/roster.json",
        "private/mcp-evidence/result.json","private/mcp-evidence/progress.json",
        "private/mcp-evidence/roster-admission.json","private/mcp-evidence/accepted-times.jsonl",
        "private/mcp-evidence/ledger/decisions.jsonl","private/mcp-evidence/egress.json",
        "private/mcp-evidence/lane-config.json","private/agent-telemetry/provider.jsonl",
        f"{name}/result.json",f"{name}/resources.json",f"{name}/exception.txt",
        f"{name}/agent/diagnostic.txt",f"{name}/agent/exit-code.txt",
        f"{name}/agent/task-instruction.json",f"{name}/artifacts/evidence/provider.jsonl",
        f"{name}/artifacts/evidence/result.json",
        f"{_MODELING_REVIEW_DIR}/test.sh",f"{_MODELING_REVIEW_DIR}/stdout.json",
        f"{_MODELING_REVIEW_DIR}/reward.json",
    }
    require(set(review.get("artifact_hashes",{}))==listed
            and all(hash_bytes((job/p).read_bytes())==digest for p,digest in review["artifact_hashes"].items()),
            "Reviewed original Modeling evidence or offline verifier changed")
    trial,_=read(folder/"result.json");job_result,_=read(job/"result.json")
    exception=trial.get("exception_info") or {}
    require(review.get("trial_id")==trial.get("id") and trial.get("verifier_result") is None
            and exception.get("exception_type")=="RuntimeError"
            and exception.get("exception_message")=="Modeling harness stopped; see private diagnostic and evaluator ledger"
            and job_result["stats"]["n_errored_trials"]==1 and job_result["stats"]["n_completed_trials"]==1
            and (folder/"agent/exit-code.txt").read_text().strip()=="0"
            and not (folder/"agent/inference.json").exists()
            and not (folder/"verifier/reward.json").exists(),
            "Original Harbor stop/exit-zero/missing native receipt does not match")
    diagnostic,_=read(folder/"agent/diagnostic.txt")
    faults=[d.get("fault") for d in diagnostic.get("diagnostics",[]) if d.get("event")=="modeling_bridge_error"]
    require(diagnostic.get("event")=="modeling_harbor_failure" and diagnostic.get("harness")==harness
            and diagnostic.get("exit_code")==0 and diagnostic.get("stdout_present") is True
            and diagnostic.get("stderr_present") is False and diagnostic.get("reason")=="structured_adapter_error"
            and len(faults)==len(diagnostic.get("diagnostics",[]))>0
            and all(isinstance(f,dict) and f.get("stage")=="call_tool" and isinstance(f.get("exception_kinds"),list)
                and bool(f["exception_kinds"]) and all(k in connection_kinds for k in f["exception_kinds"]) for f in faults),
            "Not the observed recovered bridge diagnostic in merged output")
    session=[load_json(l) for l in (job/"private/session.jsonl").read_text().splitlines()]
    instruction=session[0];terminal=session[-1];phase=session[-2]
    require(all(row.get("seq")==i for i,row in enumerate(session,1))
            and instruction.get("event")=="task_instruction" and instruction.get("harness")==harness
            and instruction.get("model")==model and instruction.get("effort")=="medium"
            and (instruction.get("version"),instruction.get("sha256"))==pick(plan,PROMPT_FIELDS)
            and terminal.get("event")=="harness_end" and terminal.get("status")=="complete"
            and phase.get("event")=="phase" and phase.get("phase")=="complete" and phase.get("submitted")==MODELING_N
            and not any(row.get("event")=="modeling_native_error" for row in session)
            and sum(row.get("event")=="tool_result" and row.get("name")=="submit_follow" for row in session)==MODELING_N
            and sum(row.get("event")=="tool_result" and row.get("name")=="current_signal" for row in session)==MODELING_N,
            "Missing original complete native session/consumed instruction proof")
    # The matching prior bridge failures must have actually been recovered.
    bridge=[row for row in session if row.get("event")=="mcp_bridge_recovery"]
    require(len(bridge)==2*len(faults),"Unmatched actual bridge recovery or diagnostic")
    for old,new in zip(bridge[::2],bridge[1::2],strict=True):
        f=old.get("fault",{})
        require(old.get("status")=="reconnecting" and new.get("status")=="recovered"
                and old.get("tool")==new.get("tool")=="current_signal" and old.get("submitted")==new.get("submitted")
                and f.get("bridge_stage")=="call_tool" and any(x["exception_kinds"]==f.get("exception_kinds") for x in faults),
                "Bridge diagnostic was not actually recovered")
    evidence,evidence_sha=read(job/"private/mcp-evidence/result.json")
    progress,_=read(job/"private/mcp-evidence/progress.json")
    require(hash_bytes((folder/"artifacts/evidence/result.json").read_bytes())==evidence_sha
            and progress.get("phase")=="complete" and progress.get("submitted")==MODELING_N
            and progress.get("issued_ordinal") is None and evidence["decisions"]==MODELING_N
            and evidence["metrics"]["scored_cases"]==MODELING_N,"Unsealed or incomplete evaluator outcome")
    prompt,_=read(folder/"agent/task-instruction.json")
    require(pick(prompt,PROMPT_FIELDS)==pick(plan,PROMPT_FIELDS),"Original task instruction receipt differs")
    resources,_=read(folder/"resources.json");all_resources,_=read(job/"resources.json")
    require(verified(resources) and all_resources.get("resource_limits_verified") is True
            and all(x.get("kernel_cgroup") is not None for x in resources.values())
            and resources["main"]["image_id"]==plan["agent_image_id"],
            "Original native resource/image proof differs")
    meter=folder/"artifacts/evidence/provider.jsonl"
    require(meter.read_bytes()==(job/"private/agent-telemetry/provider.jsonl").read_bytes(),"Original native meter differed")
    usage=summarize([meter]);returned=identity_evidence(usage,harness,model)
    require(usage.get("incomplete_responses")==0
            and set(usage.get("http_status_counts",{}))=={"200"},"Native model/provider evidence not complete")
    raw=git_blob(plan["commit"],"tasks/copy_trading_modeling/harbor/tests/test.sh").replace(
        b"expected_size=200",f"expected_size={MODELING_N}".encode(),1)
    reward,_=read(report_dir/"reward.json");stdout,_=read(report_dir/"stdout.json")
    expected_reward={k:evidence["metrics"][k] for k in ("realized_pnl_usd","scored_cases")}
    offline=review.get("offline_verifier",{})
    require((report_dir/"test.sh").read_bytes()==raw
            and hash_bytes(raw)==plan["artifact_hashes"]["tests/test.sh"]
            and reward==expected_reward and stdout=={"synthetic":False,**expected_reward}
            and offline=={"exited":0,"network":"none","image_id":resources["mcp-server"]["image_id"],
                          "script_sha256":hash_bytes(raw)},
            "Independent exact original verifier evidence mismatched")
    result={"plan":plan,"receipt":evidence,"resource_limits_verified":True,"trial_id":trial["id"],
            "provider_usage":usage,"provider_identity":{"requested_model":model,"returned_model":returned,"transport":"native-direct"}}
    provenance={"status":"reviewed-evaluator-complete-offline-exact-verifier","review_sha256":review_sha,
                "original_harbor_status":"STOP","native_child_exit_code":0,
                "original_final_stdout_available":False,"original_native_verifier_available":False,
                "original_trial_sha256":review["artifact_hashes"][f"{name}/result.json"],
                "offline_verifier_reward_sha256":review["artifact_hashes"][f"{_MODELING_REVIEW_DIR}/reward.json"],
                "offline_verifier_script_sha256":offline["script_sha256"]}
    return result,provenance


def load_modeling(harness,job,model=LUNA,*,projection="full",include_private=False):
    """Separate persistent-session report; never compare its roster as ZeroShot."""
    require((harness,model) in MODELING_ARMS.values(),"Unknown Modeling model/harness combination")
    plan,plan_sha=read(job/"batch-plan.json")
    reconciliation=None
    if (job/"batch-result.json").is_file():
        result,result_sha=read(job/"batch-result.json")
    else:
        result,reconciliation=reviewed_modeling_completion(job,plan,harness,model)
        result_sha=None
    receipt_doc=result["receipt"]
    require(plan==result["plan"] and plan["synthetic"] is False and receipt_doc["synthetic"] is False
            and plan["schema"]=="memebench-native-modeling-plan-v1" and plan["evaluation_protocol"]==MODELING_PROTOCOL
            and pick(plan,PROMPT_FIELDS)==(MODELING_PROMPT_VERSION,MODELING_PROMPT_SHA)
            and (plan["seed"],plan["size"],plan["paper_sample"],plan["fit_seconds"],plan["shared_live_seconds"],plan["native_trials"])
                ==(42,MODELING_N,True,MODELING_FIT_SECONDS,30*MODELING_N,1)
            and result["resource_limits_verified"] is True,"Incomplete/mismatched native Modeling")
    require((plan["ordered_identity_sha256"],plan["cutoff"])==(MODELING_ORDERED_SHA,MODELING_CUTOFF),
            "Modeling does not use the fixed current N500 ordered cohort/cutoff")
    require(MODELING_RELEASE_QUALIFIED,"Current N500 Modeling awaits its qualified local V2 task dataset artifact")
    require(receipt_doc["task"]=="copy_trading_modeling" and receipt_doc["seed"]==42
            and receipt_doc["paper_sample"] is True and receipt_doc["decisions"]==MODELING_N
            and receipt_doc["cutoff"]==plan["cutoff"] and receipt_doc["roster_sha256"]==plan["roster_sha256"]
            and receipt_doc["fit_limit_seconds"]==MODELING_FIT_SECONDS and receipt_doc["shared_live_limit_seconds"]==30*MODELING_N
            and receipt_doc["metrics"]["scored_cases"]==MODELING_N,"Modeling evaluator receipt mismatch")
    roster,roster_sha=read(job/"private/roster/roster.json")
    require(roster_sha==plan["roster_sha256"] and roster["dataset"]==dataset_identity(task_version=MODELING_DATASET_VERSION)
            and (roster["seed"],roster["size"],roster["paper_sample"])==(42,MODELING_N,True)
            and roster["cutoff"]==plan["cutoff"]
            and roster["ordered_identity_sha256"]==plan["ordered_identity_sha256"],"Modeling cohort mismatch")
    admission=modeling_server_roster_proof(job,plan,receipt_doc,roster,roster_sha)
    config=f"benchmarks/copy_trading_modeling/{harness}+{MODEL_LABEL[model]}-Medium/config.json"
    require(plan["configuration"]==config,"Wrong Modeling configuration")
    cfg_bytes=git_blob(plan["commit"],config);cfg=load_json(cfg_bytes)
    require((cfg["harness"],cfg["model"],cfg["reasoning_effort"])==(harness,model,"medium"),
            "Wrong modeled native harness/model")
    if model in (TERRA,SOL,ASTRA) and harness==SIMPLE:
        require(cfg.get("context_window_tokens")==({TERRA:500000,SOL:500000,ASTRA:272000}[model]),"Wrong Modeling context profile")
    template=git_blob(plan["commit"],"tasks/copy_trading_modeling/harbor/instruction.md")
    require(hash_bytes(template)==MODELING_TEMPLATE_SHA,"Modeling source template differs")
    raw=template.decode()
    rendered=raw.replace("{{SEED}}","42").replace("{{SIZE}}",str(MODELING_N)).replace("{{FIT_SECONDS}}",str(MODELING_FIT_SECONDS)).replace("{{LIVE_SECONDS}}",str(30*MODELING_N))
    require(hash_bytes(rendered.encode())==MODELING_PROMPT_SHA,"Modeling rendered task differs")
    signal_fields=pick(plan,SIGNAL_FIELDS)
    require(signal_fields==pick(receipt_doc,SIGNAL_FIELDS),"Modeling initial signal metadata lineage differs")
    signal_proof=modeling_signal_identity_proof(plan["commit"],signal_fields)
    net=network_receipt(job,plan,cfg)
    progressive=modeling_history_proof(job,plan,receipt_doc,roster)
    source=modeling_source_proof(job,plan)
    modeling_signal_identity_proof(source["service_source_commit"],signal_fields)
    modeling_signal_identity_proof(source["image_source_commit"],signal_fields)
    projection_proof=modeling_projection_proof(plan,receipt_doc,source,projection)
    native,_=read(job/"native-job-input.json");agents=native["agents"]
    require(len(agents)==1 and agents[0]["model_name"]==model and agents[0]["kwargs"]["harness"]==harness
            and (agents[0]["kwargs"].get("seed"),agents[0]["kwargs"].get("size"))==(42,MODELING_N)
            and pick(agents[0]["kwargs"],PROMPT_FIELDS)==(MODELING_PROMPT_VERSION,MODELING_PROMPT_SHA)
            and native["n_attempts"]==native["n_concurrent_trials"]==1,"Modeling live profile differs")
    folders=[]
    for path in job.glob("*/result.json"):
        trial,_=read(path)
        if trial.get("id")==result["trial_id"]:folders.append((path.parent,trial))
    require(len(folders)==1,"Missing selected Modeling native trial")
    folder,trial=folders[0]
    require(reconciliation is not None or (not trial.get("exception_info") and trial["verifier_result"]["rewards"]["scored_cases"]==MODELING_N),
            "Modeling verifier incomplete")
    evidence,evidence_sha=read(job/"private/mcp-evidence/result.json")
    require(evidence==receipt_doc,"Modeling saved evaluator evidence differs")
    prompt,_=read(folder/"agent/task-instruction.json")
    infer={} if reconciliation is not None else read(folder/"agent/inference.json")[0]
    require(pick(prompt,PROMPT_FIELDS)==(MODELING_PROMPT_VERSION,MODELING_PROMPT_SHA)
            and (reconciliation is not None or (infer["task_instruction_sha256"]==MODELING_PROMPT_SHA and infer["submitted"]==MODELING_N)),
            "Modeling task consumption/finish proof missing")
    identity=identity_evidence(result["provider_usage"],harness,model)
    require(result["provider_identity"]=={"requested_model":model,"returned_model":identity,"transport":"native-direct"},
            "Modeling provider evidence differs")
    report = {"metrics":receipt_doc["metrics"],"time":modeling_time(receipt_doc),
            "native_agent_phase_seconds":seconds(trial.get("agent_execution")),
            "provider_usage":usage_report([folder]),"compaction":compaction_report([folder],harness),
            "fit_transition":receipt_doc.get("fit_transition"),"fit_deadline_steered":infer.get("fit_deadline_steered"),
            "provenance":{"code_commit":plan["commit"],"batch_sha256":result_sha,"plan_sha256":plan_sha,
                          "evaluator_receipt_sha256":evidence_sha,"roster_sha256":roster_sha,
                          "cutoff":plan["cutoff"],"ordered_identity_sha256":plan["ordered_identity_sha256"],
                          "task_instruction_version":MODELING_PROMPT_VERSION,"task_instruction_sha256":MODELING_PROMPT_SHA,
                          "task_instruction_template_sha256":MODELING_TEMPLATE_SHA,
                          "protocol":MODELING_PROTOCOL,"dataset":roster["dataset"],**admission,**signal_proof,**projection_proof,"configuration":{"path":config,"sha256":hash_bytes(cfg_bytes)},
                          "runtime_configuration":{k:cfg[k] for k in ("provider_hosts","context_window_tokens","context_reserve_tokens") if k in cfg},
                          "network":net,"progressive_history":progressive,"mcp_source":source,"harness":harness,"requested_model":model,"returned_model":identity},
            "attempt_scope":"This complete native job only. Abandoned, incompatible prompt versions are separately archived, never pooled."}
    if reconciliation is not None:
        report["provenance"]["completion_reconciliation"]=reconciliation
        report["attempt_scope"]="This evaluator-sealed native session only; original Harbor STOP retained, exact verifier replayed offline, final raw receipt unavailable. No earlier incomplete jobs pooled."
    if include_private:
        decisions=[json.loads(line) for line in (job/"private/mcp-evidence/ledger/decisions.jsonl").read_text().splitlines()]
        report["cases"]=[{"item":c["ordinal"],"row_group":c["row_group"],"offset":c["offset"],
                          "sample_id":d["sample_id"],"signal_time":c["signal_time"],"signal_block":c["signal_block"]}
                         for c,d in zip(roster["cases"],decisions,strict=True)]
        report["ledger"]=[{"item":d["ordinal"],"follow":d["follow"],"status":"answered"} for d in decisions]
    return report


def build_modeling_report(question,evidence,rows):
    names=QUESTIONS[question];base=evidence["full"];common=base["cases"]
    require(len(common)==len(rows)==MODELING_N and
            all(len(evidence[n]["ledger"])==MODELING_N and evidence[n]["metrics"]["scored_cases"]==MODELING_N for n in names),
            "Modeling comparison requires complete current N500 arms and replay rows")
    require(all(evidence[n]["cases"]==common for n in names),"Different chronological Modeling case coordinates")
    prov=[evidence[n]["provenance"] for n in names]
    require(all((p["cutoff"],p["ordered_identity_sha256"],p["task_instruction_sha256"])==
                (MODELING_CUTOFF,MODELING_ORDERED_SHA,MODELING_PROMPT_SHA) for p in prov),
            "Modeling comparison must use the fixed current N500 prompt and ordered cohort")
    require(MODELING_RELEASE_QUALIFIED,"Current N500 Modeling awaits its qualified local V2 task dataset artifact")
    require(all(p.get("dataset")==dataset_identity(task_version=MODELING_DATASET_VERSION)
                and pick(p,SIGNAL_FIELDS)==(MODELING_SIGNAL_POLICY,MODELING_SIGNAL_PROOF_SHA)
                and p.get("roster_origin")=="mcp-server" and isinstance(p.get("server_roster_admission_sha256"),str)
                and len(p["server_roster_admission_sha256"])==64 for p in prov),
            "Modeling arms must use the same official V2 task-data identity")
    require(all(p["progressive_history"]["history_policy"]==MODELING_HISTORY_POLICY and p["progressive_history"]["history_pagination_policy"]==MODELING_PAGINATION_POLICY for p in prov),
            "Modeling arms use different history policy")
    require(all(p["evidence_projection"]==ARMS[n][2] for n,p in zip(names,prov,strict=True)),"Incorrect Modeling treatment")
    all_indices=list(range(len(common)));arms={}
    for n in names:
        e=evidence[n];metrics=score_subset(common,[d["follow"] for d in e["ledger"]],rows,all_indices)
        require(all(metrics[k]==v for k,v in e["metrics"].items()),"Canonical Modeling replay differs from accepted receipt")
        arms[n]={**{k:v for k,v in e.items() if k not in ("cases","ledger","metrics")},"metrics":metrics,"status_counts":{"answered":len(common)}}
    pairs=(("full",n) for n in names if n!="full") if question=="Q1" else itertools.combinations(names,2)
    contrasts={f"{b} minus {a}":paired_analysis(common,rows,evidence[a]["ledger"],evidence[b]["ledger"]) for a,b in pairs}
    return {"experiment":question,"task":"copy_trading_modeling","status":"completed-matched-native-direct-pnl", "seed":42,
            "size":MODELING_N,"paper_sample":True,"fit_limit_seconds":MODELING_FIT_SECONDS,"shared_live_limit_seconds":30*MODELING_N,
            "cutoff":prov[0]["cutoff"],"ordered_identity_sha256":prov[0]["ordered_identity_sha256"],
            "dataset":dataset_identity(task_version=MODELING_DATASET_VERSION),"evaluation_protocol":MODELING_PROTOCOL,"task_instruction_version":MODELING_PROMPT_VERSION,
            "task_instruction_sha256":MODELING_PROMPT_SHA,"history_policy":MODELING_HISTORY_POLICY,
            "history_pagination_policy":MODELING_PAGINATION_POLICY,**dict(zip(SIGNAL_FIELDS,pick(prov[0],SIGNAL_FIELDS))),
            "arms":arms,"contrasts":contrasts,"all_follow_reference":score_subset(common,[True]*len(common),rows,all_indices),
            "primary_endpoint":f"total realized simulated USD P&L over {MODELING_N} accepted chronological decisions",
            "analysis_sha256":hash_bytes(Path(__file__).read_bytes()),
            "scope":"No pooling with ZeroShot or historic Modeling N200; complete current N500 fit+live persistent sessions only. Supplied-evidence masks do not prohibit independent computation from retained raw history. Case-mix intervals do not measure repeat-run variability."}


def main():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("--question",choices=(*QUESTIONS,"all","modeling"),default="all")
    p.add_argument("--task",choices=("copy_trading_zeroshot","copy_trading_modeling"),default="copy_trading_zeroshot")
    p.add_argument("--shared",type=Path,required=True)
    p.add_argument("--examples",type=Path,required=True)
    p.add_argument("--job",action="append",default=[],metavar="ARM=PATH",
                   help="Completed verified job in the selected task for each requested arm; full is reusable only within that task.")
    p.add_argument("--modeling-job",action="append",default=[],metavar="HARNESS=PATH",
                   help="Only for standalone --question modeling: three Luna harnesses plus optional registered HARNESS+MODEL=PATH GPT baseline runs.")
    a=p.parse_args()
    jobs={}
    for arg in a.job:
        name,sep,path=arg.partition("=")
        if not sep or name not in ARMS or name in jobs:p.error("Provide each requested arm once as ARM=PATH")
        jobs[name]=Path(path).resolve(strict=True)
    standalone_modeling = a.question=="modeling"
    if a.modeling_job and not standalone_modeling:
        p.error("Use standalone --question modeling for --modeling-job; never mix task dataset versions under one --examples path.")
    if standalone_modeling and not a.modeling_job:
        p.error("Standalone Modeling requires the complete matching --modeling-job receipts.")
    questions=list(QUESTIONS) if a.question=="all" else ([] if standalone_modeling else [a.question])
    needed={n for q in questions for n in QUESTIONS[q]}
    if set(jobs)!=needed:p.error("Expected arms: "+", ".join(sorted(needed)))
    if standalone_modeling or a.task=="copy_trading_modeling":
        require(MODELING_RELEASE_QUALIFIED,"Current N500 Modeling awaits its qualified local V2 task dataset artifact")
    expected_version=MODELING_DATASET_VERSION if standalone_modeling or a.task=="copy_trading_modeling" else 1
    require(verify_files(a.shared,a.examples)==expected_version,
            "Select the exact task-data version for this experiment: ZeroShot V1 or Modeling V2")
    reports={}
    if needed:
        if a.task=="copy_trading_modeling":
            evidence={name:load_modeling(ARMS[name][0],jobs[name],ARMS[name][1],projection=ARMS[name][2],include_private=True) for name in needed}
            build=build_modeling_report
        else:
            evidence={name:load_arm(name,jobs[name]) for name in needed}
            build=build_report
        common=evidence["full"]["cases"]
        rows=load_replay(a.examples,common)
        reports.update({q:build(q,evidence,rows) for q in questions})
    if standalone_modeling:
        modeling_jobs={}
        for arg in a.modeling_job:
            name,sep,path=arg.partition("=")
            if not sep or name not in MODELING_ARMS or name in modeling_jobs:
                p.error("Modeling job requires one registered HARNESS[+MODEL]=PATH per arm")
            modeling_jobs[name]=Path(path).resolve(strict=True)
        if not {SIMPLE,PI,CODEX}<=set(modeling_jobs):p.error("Expected all three Luna Modeling harness jobs")
        modeled={name:load_modeling(MODELING_ARMS[name][0],job,MODELING_ARMS[name][1])
                 for name,job in modeling_jobs.items()}
        require(len({(e["provenance"]["cutoff"],e["provenance"]["ordered_identity_sha256"],pick(e["provenance"],SIGNAL_FIELDS)) for e in modeled.values()})==1,
                "Modeling arms differ in cutoff, ordered signal cohort or initial signal metadata")
        reports["Modeling"]={"arms":modeled,"seed":42,"size":MODELING_N,
            "evaluation_protocol":MODELING_PROTOCOL,"task_instruction_version":MODELING_PROMPT_VERSION,
            "task_instruction_sha256":MODELING_PROMPT_SHA,"history_policy":MODELING_HISTORY_POLICY,
            "history_pagination_policy":MODELING_PAGINATION_POLICY,
            "dataset":dataset_identity(task_version=MODELING_DATASET_VERSION),
            **dict(zip(SIGNAL_FIELDS,pick(next(iter(modeled.values()))["provenance"],SIGNAL_FIELDS))),
            "scope":"Separate progressive as-of fit+live persistent sessions; not the ZeroShot paper cohort."}
    print(json.dumps(reports,indent=2,allow_nan=False))

if __name__=="__main__":
    main()
