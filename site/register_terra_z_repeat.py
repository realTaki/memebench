#!/usr/bin/env python3
"""Accept a genuine terminal Terra ZeroShot repeat on the authoritative host.

No inference, launcher, credentials, push, or model access. The operator
supplies the exact existing native job and qualification, and must separately
verify cleanup and two-slot admission before launching another arm. This
command refuses nonterminal, unqualified or duplicate runs; a successful
invocation seals private evidence, writes an aggregate-only public report,
and updates both benchmark surfaces from the same full-case observation.
"""
import argparse
from datetime import datetime,timezone
import fcntl
import json
from pathlib import Path
import subprocess
import sys

from derive_repeat_receipt import (CORE,Q4,TERRA_Z,TERRA_Z_SCOPE,TERRA_HARNESSES,
                                    read,sha,resolve_job,source_rows,aggregate,check,
                                    derive,validate_terra_z_report,registry)
from repeat_metrics import RECEIPT,refresh,refresh_progress

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def now():
    return datetime.now(timezone.utc).isoformat()

def instant(value):
    t=datetime.fromisoformat(value)
    return t if t.tzinfo is not None else t.replace(tzinfo=timezone.utc)


def terminal_status(job):
    status=(job.parent.parent/"status.log").read_text().splitlines()
    assert len(status)>=3 and status[-1].endswith("END zero=0 modeling=0")
    assert "COMPLETE zero" in status[-2] and status[-2].endswith("exit=0")
    d,_=read(job,Path("result.json"));s=d["stats"]
    assert d["finished_at"] and s["n_completed_trials"]==200
    assert all(s[k]==0 for k in ("n_running_trials","n_pending_trials","n_cancelled_trials","n_retries"))
    return status,d


def peer_topology(repo,job,launch,terminal):
    """Bind peers from observed qualification/launch receipts and actual native times.

    No assumption that alignment on host implies timing equivalence. Any
    later actual job naming this run as its active peer is included.
    """
    b=repo/"processing/harbor-jobs";d,_=read(job,Path("result.json"))
    start=instant(d["started_at"]);end=instant(d["finished_at"])
    candidates={}
    if launch.get("active_peer"):
        ap=launch["active_peer"];candidates[ap["job"]]=["peer-at-own-admission"]
    for p in b.glob("qualify-*/launch-admission.json"):
        r=json.loads(p.read_text());ap=r.get("active_peer")
        if not isinstance(ap,dict) or ap.get("job")!=job.name:continue
        out=r.get("output")
        if not isinstance(out,str):continue
        root=(repo/out).resolve()
        if not root.is_relative_to(b.resolve()) or not root.is_dir():continue
        others=[j.parent for j in root.glob("*/*/batch-plan.json") if (j.parent/"result.json").exists()]
        assert len(others)<=1
        if others and others[0].name!=job.name:
            candidates.setdefault(others[0].name,[]).append("later-admission-receipt")
    observed=[]
    for name,why in sorted(candidates.items()):
        other=resolve_job(repo,name);r,_=read(other,Path("result.json"))
        a=instant(r["started_at"])
        z=instant(r["finished_at"]) if r.get("finished_at") else end
        overlap=(min(end,z)-max(start,a)).total_seconds()
        if overlap>0:
            observed.append({"job":name,"actual_native_overlap_seconds":overlap,"receipt_basis":why})
    declared=launch.get("active_peer")
    if declared:
        assert any(p["job"]==declared["job"] for p in observed)
    return {"scope":TERRA_Z_SCOPE,"own_mcp":True,"parallel_trials_per_arm":1,
            "condition":"peer-loaded" if observed else "solo",
            "observed_peer_jobs":[p["job"] for p in observed],"observed_overlap":observed,
            "native_started_at":d["started_at"],"native_finished_at":d["finished_at"],
            "interpretation":"Descriptive actual overlapping native job intervals; not controlled performance or host-solo equivalence."}


def private_write_new(path,doc):
    payload=json.dumps(doc,indent=2,sort_keys=True)+"\n"
    if path.exists():
        # Accept idempotent retry of exact content; only audit check time varies.
        old=json.loads(path.read_text())
        assert {k:v for k,v in old.items() if k!="verified_utc"}=={k:v for k,v in doc.items() if k!="verified_utc"},path
    else:
        with path.open("x") as f:f.write(payload)
    return sha(path.read_bytes())


def seal(repo,job,qualification,ordinal,h):
    from experiments.native_score import load_arm
    from tasks._harbor.resources import verified

    status,native=terminal_status(job)
    q,qd=read(qualification,Path("independent-qualification-receipt.json"))
    launch,ld=read(qualification,Path("launch-admission.json"))
    start,sd=read(qualification,Path("actual-live-start-receipt.json"))
    plan,ph=read(job,Path("batch-plan.json"));batch,bh=read(job,Path("batch-result.json"))
    resource,rh=read(job,Path("resources.json"))
    assert start["actual_job"]==job.name and start["actual_plan_sha256"]==ph
    assert q["frozen_source"]==plan["commit"]==launch["source"]
    assert q["state"]=="qualified actual MCP roster no model request"
    assert q["historical_core"]==launch["historical_core"] and launch["ordinal_total"]==ordinal
    assert launch["qualification_sha256"]==qd and launch["queue"]==q["queue"]==f"terra-{h.lower()}-zero"
    assert start["admission_sha256"]==q["admission_sha256"]==plan["server_roster_admission_sha256"]
    assert start["exact_same_roster_cases"]==200
    assert plan["evidence_projection"]=="full" and plan["provider_block_policy"]=="explicit-provider-block-v1"
    assert plan["queue_sha256"]==q["ordered_identity_sha256"] and plan["task_instruction_sha256"]==q["instruction_sha256"]
    assert sha((job/"private/roster.json").read_bytes())==plan["roster_sha256"]
    harness=TERRA_HARNESSES[h]
    assert q["harness"]==harness and plan["requested_model"]=="gpt-6.1-terra"
    assert q["configuration_sha256"]==sha((repo/plan["configuration"]).read_bytes())
    qualified_job,=qualification.glob("zero/copy_trading_zeroshot-*")
    assert sha((qualified_job/"batch-plan.json").read_bytes())==q["plan_sha256"]
    assert read(qualified_job,Path("private/roster.json"))[0]==read(job,Path("private/roster.json"))[0]
    assert read(qualified_job,Path("native-job-input.json"))[0]["agents"]==read(job,Path("native-job-input.json"))[0]["agents"]
    a=load_arm(harness+"+gpt-6.1-terra",job)
    assert a["status_counts"]==batch["status_counts"] and a["provider_blocked"]==batch["provider_blocked"]
    assert a["metrics"]["scored_cases"]==len(a["cases"])==len(a["ledger"])==200
    assert native["stats"]["n_errored_trials"]==a["status_counts"]["timeout"]
    assert not a["provenance"]["infrastructure_attempt_count"]
    assert all(r["job"]==job.name for r in batch["cases"])
    ids=[bytes.fromhex(c["sample_id"]) for c in a["cases"]]
    coords=[(c["row_group"],c["offset"]) for c in a["cases"]]
    rows,_=source_rows(repo,"ZeroShot",ids,coords)
    votes=[r["follow"] for r in a["ledger"]];check(aggregate(rows,votes,list(range(200))),a["metrics"])
    # Reuse the already-accepted actual mainboard core on exactly these rows.
    historical=resolve_job(repo,q["historical_core"])
    previous=load_arm(harness+"+gpt-6.1-terra",historical)
    assert previous["cases"]==a["cases"]
    prior=[r["follow"] for r in previous["ledger"]];check(aggregate(rows,prior,list(range(200))),previous["metrics"])
    paired={"both_follow":sum(x and y for x,y in zip(prior,votes)),"both_skip":sum(not x and not y for x,y in zip(prior,votes)),
            "follow_to_skip":sum(x and not y for x,y in zip(prior,votes)),"skip_to_follow":sum(not x and y for x,y in zip(prior,votes))}
    paired["changed_decisions"]=paired["follow_to_skip"]+paired["skip_to_follow"]
    paired["agreement_pct"]=100*(paired["both_follow"]+paired["both_skip"])/200
    paired["scope"]="Matched decisions versus historical Core; descriptive, no causal or controlled timing interpretation."
    assert resource["resource_limits_verified"] and len(resource["trials"])==200 and resource["host"]["swap_total_bytes"]==0
    assert all(verified(t,reviewed_host_swap_total_bytes=0) for t in resource["trials"].values())
    assert len({t["mcp-server"]["container_id"] for t in resource["trials"].values()})==1
    selected={};unmatched=0
    for case,row in zip(batch["cases"],a["ledger"],strict=True):
        i=case["item"]
        folders=[p.parent for p in job.glob(f"case-{i:03d}__*/result.json") if read(p.parent,Path("result.json"))[0]["id"]==case["trial_id"]]
        folder,=folders
        subs=["result.json","agent/task-instruction.json","artifacts/evidence/result.json","artifacts/evidence/provider.jsonl","verifier/reward.json"]
        if row["status"]=="answered":subs.append("agent/inference.json")
        if row["status"]=="timeout":subs.append("exception.txt")
        for sub in subs:
            path=folder/sub
            if sub=="artifacts/evidence/provider.jsonl" and not path.exists():
                # Missing meter is unknown, not a fabricated zero record.
                unmatched+=1;continue
            assert path.is_file(),(i,sub)
            selected[str(path.relative_to(job))]=sha(path.read_bytes())
        assert selected[str((folder/"artifacts/evidence/result.json").relative_to(job))]==case["evidence_sha256"]
        file=job/"private/agent-telemetry"/f"case-{i:03d}"/"session.jsonl"
        if file.exists():
            for line in file.open():
                event=json.loads(line)
                if event.get("event") not in ("tool_call","tool_result"):continue
                name=str(event.get("name","")).lower()
                assert not any(x in name for x in ("web_search","websearch","web_fetch","browse_web"))
    artpaths=("batch-plan.json","batch-result.json","aggregate.json","native-job-input.json","resources.json","result.json",
              "private/roster.json","private/decisions.json","private/mcp-evidence/roster-admission.json","private/mcp-evidence/egress.json")
    artifacts={p:sha((job/p).read_bytes()) for p in artpaths}
    rec={"schema":"memebench-terra-zeroshot-descriptive-repeat-v1","status":"native_complete_independently_verified",
         "job":job.name,"ordinal":ordinal,"scope":TERRA_Z_SCOPE,"model":"gpt-6.1-terra","harness":harness,"reasoning_effort":"medium",
         "seed":42,"count":200,"projection":"full","timeout_seconds":300,"dataset":q["dataset"] if "dataset" in q else read(repo,CORE)[0]["task_rosters"]["ZeroShot"]["dataset"],
         "frozen_source":plan["commit"],"historical_core_job":q["historical_core"],"historical_core_report_sha256":q["historical_core_report_sha256"],
         "qualification_sha256":qd,"actual_live_start_receipt_sha256":sd,"launch_admission_sha256":ld,
         "provenance":a["provenance"],"ordered_cohort_sha256":plan["queue_sha256"],"provider_block_policy":plan["provider_block_policy"],
         "native_terminal_status":"COMPLETE exit=0 END0","actual_execution_topology":peer_topology(repo,job,launch,native),
         "metrics":a["metrics"],"status_counts":a["status_counts"],"provider_blocked":a["provider_blocked"],"observations":a["observations"],
         "paired_historical_core":paired,"artifact_hashes":artifacts,"coordinator_status_sha256":sha((job.parent.parent/"status.log").read_bytes()),
         "case_provider_meter_files_missing":unmatched,"independent_full_source_replay":True,"verified_utc":now()}
    selected_path=job.parent.parent/"selected-case-artifacts.sha256.json"
    rec["selected_case_artifact_manifest_sha256"]=private_write_new(selected_path,selected)
    terminal=job.parent.parent/"independent-terminal-receipt.json"
    rec["independent_terminal_receipt_sha256"]=private_write_new(terminal,rec)
    return rec


def write_json(path,doc):
    path.write_text(json.dumps(doc,indent=2,sort_keys=True)+"\n")


def publish(repo,doc,h):
    manifest=repo/TERRA_Z;path=Q4/f"terra-zeroshot-{h.lower()}-r{doc['ordinal']}.json";report=repo/path
    assert not report.exists()
    old_manifest=read(repo,TERRA_Z)[0] if manifest.exists() else {"schema":"memebench-terra-zeroshot-descriptive-registry-v1","runs":[]}
    selected=sorted(r["ordinal"] for r in old_manifest["runs"] if r["harness"]==h)
    assert selected==([] if doc["ordinal"]==2 else [2])
    core,_=read(repo,CORE);c=core["groups"][h]["ZeroShot"]["Terra"];core_doc,_=read(repo,Path(c["report"]))
    entry={"harness":h,"ordinal":doc["ordinal"],"job":doc["job"],"report":str(path),
           "report_sha256":sha((json.dumps(doc,indent=2,sort_keys=True)+"\n").encode()),
           "terminal_receipt_sha256":doc["independent_terminal_receipt_sha256"]}
    validate_terra_z_report(doc,entry,c,core["task_rosters"]["ZeroShot"],core_doc)
    assert doc["job"] not in {r["job"] for r in registry(repo)}
    watched=[manifest,report,repo/RECEIPT,repo/"site/index.html",repo/"site/progress/index.html"]
    before={p:p.read_bytes() if p.exists() else None for p in watched}
    previous,_=read(repo,RECEIPT)
    try:
        write_json(report,doc);assert sha(report.read_bytes())==entry["report_sha256"]
        old_manifest["runs"].append(entry);write_json(manifest,old_manifest)
        derived=derive(repo)
        old={r["job"]:r for r in previous["runs"]};new={r["job"]:r for r in derived["runs"]}
        assert all(new[k]==v for k,v in old.items())
        expected={doc["job"]}
        if doc["ordinal"]==2:expected.add(c["job"])
        assert set(new)-set(old)==expected
        write_json(repo/RECEIPT,derived)
        main,groups=refresh((repo/"site/index.html").read_text(),repo)
        progress=refresh_progress((repo/"site/progress/index.html").read_text(),groups)
        (repo/"site/index.html").write_text(main);(repo/"site/progress/index.html").write_text(progress)
    except BaseException:
        # Only these exact staged public files; private seal stays intact.
        for p,data in before.items():
            if data is None:
                if p.exists():p.unlink()
            else:p.write_bytes(data)
        raise
    print(f"Accepted {doc['job']} as Terra {h} ZeroShot R{doc['ordinal']} (full 200); {len(groups)} repeated groups / {len(derived['runs'])} observations. Both surfaces refreshed, no inference/push.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job",required=True);parser.add_argument("--qualification",required=True,type=Path)
    parser.add_argument("--harness",required=True,choices=TERRA_HARNESSES);parser.add_argument("--ordinal",required=True,type=int,choices=(2,3))
    args=parser.parse_args();repo=ROOT
    assert Path.cwd()==repo and not subprocess.check_output(["git","status","--porcelain"],text=True).strip(), "Use clean canonical tree"
    job=resolve_job(repo,args.job);qual=args.qualification.resolve();b=(repo/"processing/harbor-jobs").resolve()
    assert qual.parent==b and qual.name.startswith(f"qualify-terra-{args.harness.lower()}-zeroshot200-r{args.ordinal}-")
    lock=b/".terra-z-publication.lock"
    with lock.open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        doc=seal(repo,job,qual,args.ordinal,args.harness)
        publish(repo,doc,args.harness)


if __name__=="__main__": main()
