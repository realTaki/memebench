"""Trusted ZeroShot roster, trial receipts and native Harbor batch reconciliation."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
import random
import re
from pathlib import Path
import subprocess
import argparse

COUNT = 200
SEED = 42
SECONDS = 300
ROOT = Path(__file__).resolve().parents[2]


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def atomic_json(path, value):
    path = Path(path)
    pending = path.with_suffix(".partial")
    with os.fdopen(os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(encoded(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    pending.replace(path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def preflight(shared, examples, commit, seed=SEED, size=COUNT, paper_only=True):
    from . import CopyTrading
    from .queue import task_queue
    from .release import verify_files, verify_cohort_data, receipt, ranked, dataset_identity
    task_version=verify_files(shared, examples)
    task = CopyTrading.from_dataset(shared, task_dataset=examples)
    rows = task_queue(task, seed=seed, count=size, paper_only=paper_only)
    official = ranked(seed, size, paper_only)
    if official:
        verify_cohort_data(task, rows, size)
    cases = []
    for ordinal, sample in enumerate(rows, 1):
        sid = sample["sample_id"]
        group, offset, _ = task.evaluation.issued[sid]
        cases.append({"item": ordinal, "sample_id": sid, "row_group": group, "offset": offset})
    doc = {"schema": "memebench-zeroshot-roster-v1", "commit": commit,
           "dataset": dataset_identity(task_version), "seed": seed, "size": size, "paper_only": paper_only,
           "release": receipt(commit, size, task_version) if official else None,
           "queue_sha256": sha256("".join(c["sample_id"] + "\n" for c in cases).encode()).hexdigest(),
           "cases": cases}
    return doc


def load_case(task, path, digest, ordinal):
    raw = Path(path).read_bytes()
    if len(raw) > 4*1024*1024 or sha256(raw).hexdigest() != digest:
        raise ValueError("Roster digest mismatch")
    doc = json.loads(raw)
    cases = doc["cases"]
    seed, size = doc["seed"], doc["size"]
    if (doc["schema"] != "memebench-zeroshot-roster-v1" or type(seed) is not int
            or type(size) is not int or not 1 <= size <= 10000 or len(cases) != size
            or not 1 <= ordinal <= size or len({c["sample_id"] for c in cases}) != size
            or cases[ordinal-1]["item"] != ordinal or type(doc["paper_only"]) is not bool):
        raise ValueError("Invalid issued roster")
    from .release import COHORTS, receipt, ranked, dataset_identity
    ordered = sha256("".join(c["sample_id"] + "\n" for c in cases).encode()).hexdigest()
    official = ranked(seed, size, doc["paper_only"])
    if doc["queue_sha256"] != ordered or (official and ordered != COHORTS[size][1]):
        raise ValueError("Roster order does not match its declared queue")
    release = doc["release"]
    task_version=getattr(task.evaluation,"examples_version",1)
    if (doc["dataset"] != dataset_identity(task_version)
            or release != (receipt(doc["commit"], size, task_version) if official else None)):
        raise ValueError("Roster release pins changed")
    row = cases[ordinal-1]
    sample = task.evaluation.issue_direct(row["row_group"], row["offset"], row["sample_id"])
    return sample, doc


def synthetic_id(seed, size, ordinal):
    selected = random.Random(seed).sample(range(1,size+1), size)[ordinal-1]
    return sha256(f"synthetic:{seed}:{selected}".encode()).hexdigest()[:32], selected


def synthetic_case(ordinal, shared, examples, seed=SEED, size=3):
    """Distinct invented observations/labels; never actual benchmark data."""
    from .synthetic_example import SyntheticTask
    data = json.loads((Path(shared) / "fixture.json").read_text())
    score = json.loads((Path(examples) / "fixture.json").read_text())
    if not 1 <= ordinal <= size:
        raise ValueError("Synthetic case ordinal outside declared size")
    sid, selected = synthetic_id(seed, size, ordinal)
    sample = data["sample"]
    sample["first_trade"] = {**sample["first_trade"], "amount_usd": 120 * selected}
    score.update(sample_id=sid, gross_buy_cost_usd=1,
                 gross_sell_proceeds_usd=selected + 1, net_swap_cashflow_usd=selected)
    return SyntheticTask(data["bot_comments"]), sample, score


def _instant(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def reconcile_trial(trial, record, *, timeout, expected, synthetic, participant_no_answer=None, reviewed_legacy=False, expected_auth_mode="subscription_oauth"):
    """Use Harbor's phase timestamps and exception, not a second MCP timer."""
    if (record["item"] != expected["item"] or record["sample_id"] != expected["sample_id"]
            or record["release"] != expected["release"] or record["synthetic"] is not synthetic):
        raise ValueError("Trial identity/release mismatch")
    phase = trial["agent_execution"]
    start, finish = _instant(phase["started_at"]), _instant(phase["finished_at"])
    exc = (trial.get("exception_info") or {}).get("exception_type")
    if exc is not None and exc != "AgentTimeoutError" and not reviewed_legacy:
        raise ValueError("Unresolved trial infrastructure/agent failure: " + str(exc))
    cutoff = min(finish, start + timedelta(seconds=timeout))
    answered = record["status"] == "submitted"
    if participant_no_answer and participant_no_answer.get("reason")=="provider_blocked" and (answered or exc is not None or record.get("follow") is not None or record.get("submitted_at") is not None):
        raise ValueError("Provider blocked outcome conflicts with native decision or execution failure")
    submitted_at = _instant(record["submitted_at"]) if answered else None
    timely = answered and start <= submitted_at < cutoff
    if timely and type(record["follow"]) is bool:
        status, follow = "answered", record["follow"]
    elif exc == "AgentTimeoutError":
        status, follow = "timeout", False
    elif (record["status"]=="unanswered" and participant_no_answer is not None
          and 0 <= (finish-start).total_seconds() <= timeout):
        from tasks._harbor.outcome import receipt_is_no_answer
        if not receipt_is_no_answer(participant_no_answer, expected_auth_mode):
            raise ValueError("Invalid explicit no-answer receipt")
        status,follow="no_answer",False
    else:
        raise ValueError("Trial ended without a timely decision")
    row={"item": record["item"], "sample_id": record["sample_id"], "release": record["release"],
         "status": status, "follow": follow,
         "seconds": (submitted_at-start).total_seconds() if timely else (finish-start).total_seconds() if status=="no_answer" else timeout}
    if status=="no_answer":
        row.update(no_answer_reason=participant_no_answer["reason"],legacy_uncertain=reviewed_legacy)
        if participant_no_answer["reason"]=="provider_blocked":
            row["provider_block"]=participant_no_answer["provider_block"]
    return row


# Resume only a pinned roster across reviewed infrastructure-only repairs.
# Raw prior receipts retain their original commit and digest; never rewrite them.
RESUME_CHANGES = {
    "tasks/_harbor/serve.py", "tasks/_harbor/persistent.py",
    "tasks/_harbor/resources.py", "tasks/_harbor/harbor_agent.py",
    "tasks/_harbor/provider_recovery.py", "tasks/tests/test_harbor_provider_recovery.py",
    "tasks/_harbor/run.py", "tasks/_harbor/run_shared.sh", "tasks/_harbor/job_session.py", "tasks/_harbor/meter.py", "tasks/_harbor/network.py",
    "benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/native-meter.mjs",
    "tasks/_harbor/tests/run_shared.sh", "tasks/_harbor/tests/shared-qualification.json",
    "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/direct.test.mjs",
    "tasks/_harbor/zeroshot_job.py", "tasks/_harbor/README.md", "tasks/_harbor/provider.py",
    "tasks/copy_trading_zeroshot/harbor_batch.py",
    "tasks/copy_trading_zeroshot/score_run.py",
    # Restore the single existing 300-second Harbor deadline, improve
    # diagnostic receipts, and recover only at an inter-case MCP boundary.
    "tasks/copy_trading_zeroshot/agent/local_trace.py",
    "tasks/copy_trading_zeroshot/agent/native-local-trace.mjs",
    "tasks/copy_trading_zeroshot/agent/runner.py",
    "tasks/tests/test_native_tool_trace.py",
    "tasks/tests/test_native_tool_trace.mjs",
    "benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/adapter.mjs",
    "benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/orchestrate.mjs",
    "tasks/copy_trading_zeroshot/agent/mcp_client.py",
    "tasks/copy_trading_zeroshot/mcp/server.py",
    "tasks/copy_trading_zeroshot/harbor_service.py",
    "tasks/tests/test_query_artifacts.py", "tasks/_harbor/recovery_probe.py",
    "tasks/_harbor/query_concurrency_probe.py",
    "tasks/tests/test_zeroshot_harbor_batch.py", "tasks/tests/test_harbor_resources.py",
    "tasks/tests/test_harbor_reviewed_profile.py",
    "tasks/tests/test_harbor_outcomes.py", "tasks/_harbor/participant.py", "tasks/_harbor/outcome.py",
    "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/adapter.py",
    # Reviewed Codex-only transport treatment leaves Simple/Pi unchanged.
    "benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/run.mjs",
    "benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/launcher.mjs",
}


def verify_resume_revision(original, current, configuration=None):
    if original == current:
        return
    if configuration is not None:
        from tasks._harbor.rate_limit_recovery import source_equivalence
        if source_equivalence(original,current,configuration):
            return
    subprocess.run(["git","merge-base","--is-ancestor",original,current],cwd=ROOT,check=True)
    changes=set(subprocess.check_output(["git","diff","--name-only",original,current],cwd=ROOT,text=True).splitlines())
    # Separate Modeling task instructions/fit deadline and documentation/site
    # do not change an independent ZeroShot treatment. Keep its exact prompt,
    # data and adapter files subject to the existing source review.
    changes={c for c in changes if not c.startswith(("site/","docs/","experiments/Q4-repeatability/",
        "tasks/copy_trading_modeling/","benchmarks/copy_trading_modeling/","tasks/tests/test_modeling_"))
        and c not in {"AGENTS.md","README.md","LICENSING.md","benchmarks/.gitignore",
                      "experiments/native_score.py","tasks/tests/test_native_experiment_score.py","tasks/tests/test_prompt_handoff.py"}}
    identity_path="tasks/copy_trading_zeroshot/evaluation_identity.py"
    if identity_path in changes:
        from tasks._harbor.provider_recovery import reviewed_transport_source_transition
        if reviewed_transport_source_transition(ROOT,original,current):
            changes.remove(identity_path)
    if not changes <= RESUME_CHANGES:
        raise ValueError("Recovery revision changes benchmark treatment: "+str(sorted(changes-RESUME_CHANGES)))


def prior_jobs(job):
    path=Path(job)/"private"/"resume.json"
    parents=[Path(p).resolve(strict=True) for p in json.loads(path.read_text())["prior_jobs"]] if path.is_file() else []
    chain=[*parents,Path(job).resolve(strict=True)]
    if len(chain)!=len(set(chain)):
        raise ValueError("Duplicate resumed job")
    return chain


def participant_receipt(directory, expected_auth_mode="subscription_oauth", *, harness=None, model=None, block_policy=None):
    path=directory/"agent/inference.json"
    if not path.is_file():return None
    data=json.loads(path.read_text())
    from tasks._harbor.outcome import receipt_is_no_answer
    if data.get("reason")=="provider_blocked":
        from tasks._harbor.provider_block import POLICY,verify_meter
        if block_policy!=POLICY or not receipt_is_no_answer(data,expected_auth_mode):
            raise ValueError("Provider block requires the prospective pinned outcome policy")
        proof=verify_meter(directory/"artifacts/evidence/provider.jsonl",harness,model)
        prompt=json.loads((directory/"agent/task-instruction.json").read_text())
        if (not isinstance(data.get("task_instruction_sha256"),str) or data["task_instruction_sha256"]!=prompt.get("task_instruction_sha256")
                or data.get("harness")!=harness or data.get("provider_block")!=proof):
            raise ValueError("Provider blocked receipt differs from native evidence")
    return data if receipt_is_no_answer(data,expected_auth_mode) else None


def reviewed_legacy_no_answer(job,directory,trial,record,observed):
    """Exact owner-reviewed ambiguous original attempt: never rerun for better luck.
    The private review binds all original files by hash; do not fabricate a
    verifier receipt or treat all historical errors as skips.
    """
    path=job/"private/reviewed-no-answer.json"
    if not path.is_file():return None
    review=json.loads(path.read_text())
    if review.get("schema")!="memebench-legacy-no-answer-review-v1":
        raise ValueError("Unknown legacy review format")
    entries=[r for r in review.get("reviewed",[]) if r.get("trial_id")==trial["id"] and r.get("item")==record["item"]]
    if not entries:return None
    if len(entries)!=1:raise ValueError("Duplicate legacy review")
    r=entries[0]
    required={"result.json","artifacts/evidence/result.json","artifacts/evidence/provider.jsonl","agent/diagnostic.txt","agent/exit-code.txt"}
    if r["reason"]=="legacy_unclassified_codex_failure":
        required.update({"resources.json","artifacts/evidence/query-events.jsonl","artifacts/agent/native-tools.jsonl"})
    if set(r["artifact_hashes"])!=required or any(sha256((directory/f).read_bytes()).hexdigest()!=h for f,h in r["artifact_hashes"].items()):
        raise ValueError("Original legacy review artifacts changed")
    completed=[e for e in observed if e.get("event")=="response.completed"]
    terminal=[e for e in observed if e.get("event") in ("response.completed","response.done","response.incomplete","response.failed")]
    diag=(directory/"agent/diagnostic.txt").read_text()
    if r["reason"]=="legacy_unclassified_adapter_failure":
        cause="Adapter did not return a complete Boolean: error" in diag
    elif r["reason"]=="legacy_unclassified_codex_failure":
        # Exact reviewed old runtime failure with no retained SDK fault code.
        # All provider responses completed and no data request remained open;
        # this is a conservative $0 no-answer, NOT a verified participant
        # cause or a fabricated successful native verifier.
        q=[json.loads(l) for l in (directory/"artifacts/evidence/query-events.jsonl").read_text().splitlines()]
        starts={x["request"] for x in q if x["event"]=="dispatch"}
        closed={x["request"] for x in q if x["event"]=="completed"}
        http=[e for e in observed if e.get("event")=="http"]
        phase=trial["agent_execution"]
        cause=(
            'Adapter infrastructure: {"reason": "unclassified_infrastructure", "diagnostics": []}' in diag
            and r.get("decision")=="unresolved_runtime_no_answer_skip"
            and r.get("native_verifier")=="original_exception"
            and record.get("submitted_at") is None and trial.get("verifier_result") is None
            and 0<(_instant(phase["finished_at"])-_instant(phase["started_at"])).total_seconds()<SECONDS
            and all(e["event"] in ("response.completed","response.done") for e in terminal)
            and {e["request"] for e in http}=={e["request"] for e in terminal}
            and len(http)==len(terminal)==len({e["request"] for e in http})
            and starts==closed and not any(x["event"] in ("failed","cancelled") for x in q))
        next_trial=r.get("next_trial_cancelled_before_agent","")
        if not re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",next_trial):cause=False
        else:
            next_result=job/next_trial/"result.json"
            nxt=json.loads(next_result.read_text())
            cause=(cause and int(next_trial.split("__")[0][5:])==record["item"]+1
                   and sha256(next_result.read_bytes()).hexdigest()==r.get("next_result_sha256")
                   and nxt.get("agent_execution") is None
                   and (nxt.get("exception_info") or {}).get("exception_type")=="CancelledError"
                   and not (job/next_trial/"artifacts/evidence/provider.jsonl").exists())
    elif r["reason"]=="legacy_output_token_limit":
        from tasks._harbor.outcome import diagnostics,pi_output_limit,is_output_limit
        cause=any(is_output_limit(n) or any(pi_output_limit(f) for f in n.get("failures",[]))
                  for n in diagnostics(diag))
    else:cause=False
    if (not cause or r["effective_follow"] is not False or
        r["realized_pnl_usd"]!=0 or record["status"]!="unanswered" or record.get("follow") is not None or
        (trial.get("exception_info") or {}).get("exception_type")!="RuntimeError" or
        len(terminal)!=r["actual_provider_requests"] or not terminal or
        any(e.get("status")!=200 for e in observed if e.get("event")=="http") or
        {e.get("model") for e in terminal}!={r["returned_model"]}):
        raise ValueError("Unverified legacy no-answer review")
    return {"status":"no_answer","follow":None,"auth_mode":"subscription_oauth","reason":r["reason"],
            "usage":{"metered_requests":len(completed),"terminal_requests":len(terminal)}}


def reviewed_reader_stall(job, directory, trial, record, review, path):
    """Bind this explicitly reviewed concurrent-reader failure to native receipts."""
    relative=directory.name+"/artifacts/evidence/"
    proof_path="private/query-race-reproduction.json"
    required={directory.name+"/result.json",directory.name+"/resources.json",
              relative+"result.json",relative+"provider.jsonl",relative+"query-events.jsonl",
              relative+"query-audit.jsonl",proof_path}
    interrupted=review.get("kind")=="interrupted"
    if interrupted:
        snapshot="private/interrupted-case-"+str(record["item"]).zfill(3)+"/"
        required.update(snapshot+n for n in ("active.json","decision.json","provider.jsonl",
                                              "query-events.jsonl","stop-reason.json"))
    if set(review["artifact_hashes"])!=required or any(
         sha256((job/f).read_bytes()).hexdigest()!=h for f,h in review["artifact_hashes"].items()):
        raise ValueError("Reviewed reader-stall source evidence changed")
    if (record["status"]!="unanswered" or record.get("follow") is not None or
        record.get("submitted_at") is not None or
        review.get("decision")!="invalid_infrastructure_diagnostic_retry_once"):
        raise ValueError("A sealed or unreviewed attempt cannot be retried")
    phase=trial["agent_execution"]
    finish=_instant(phase["finished_at"])
    elapsed=(finish-_instant(phase["started_at"])).total_seconds()
    exception=(trial.get("exception_info") or {}).get("exception_type")
    if interrupted:
        active=json.loads((job/(snapshot+"active.json")).read_text())
        decision=json.loads((job/(snapshot+"decision.json")).read_text())
        stop=json.loads((job/(snapshot+"stop-reason.json")).read_text())
        if (exception!="CancelledError" or not 0<elapsed<SECONDS or
            active!={"item":record["item"],"trial":directory.name} or
            any(decision.get(k)!=record.get(k) for k in ("item","sample_id","status","follow","submitted_at","roster_sha256")) or
            stop.get("trial")!=directory.name or stop.get("reason")!="repeat_concurrent_mcp_queries_never_completed" or
            (job/(snapshot+"provider.jsonl")).read_bytes()!=(job/(relative+"provider.jsonl")).read_bytes() or
            (job/(snapshot+"query-events.jsonl")).read_bytes()!=(job/(relative+"query-events.jsonl")).read_bytes()):
            raise ValueError("Missing matching interrupted reader-stall attempt")
    elif exception!="AgentTimeoutError" or elapsed<SECONDS-1:
        raise ValueError("Missing matching native timeout")
    events=[json.loads(l) for l in (job/(relative+"query-events.jsonl")).read_text().splitlines()]
    ended={e["request"] for e in events if e["event"] in ("completed","cancelled","failed")}
    pending=[e for e in events if e["event"]=="dispatch" and e["request"] not in ended]
    if not pending or max((finish-_instant(e["at"])).total_seconds() for e in pending)<120:
        raise ValueError("No sustained unfinished reader request")
    proof=json.loads((job/proof_path).read_text())
    fixed=[r for r in proof["fixed_reproductions"] if r["item"]==record["item"]]
    if (proof["schema"]!="memebench-shared-reader-reproduction-v1" or not proof["old_reproductions"] or
        len(fixed)<3 or any(r["dispatched"]!=r["completed"] or r["pending"]!=0 for r in fixed)):
        raise ValueError("Reader fix requires repeated same-case no-model replay")
    meter=job/(relative+"provider.jsonl")
    provider=[json.loads(l) for l in meter.read_text().splitlines()]
    terminals=[e for e in provider if e.get("event") in ("response.completed","response.done","response.incomplete","response.failed")]
    if (not terminals or len(terminals)!=review["actual_provider_requests"] or
        any(e.get("status")!=200 for e in provider if e.get("event")=="http") or
        {e.get("model") for e in terminals}!={"gpt-6-luna"}):
        raise ValueError("Original provider usage must remain measured")
    return {"item":record["item"],"job":job.name,"trial":directory.name,"trial_id":trial["id"],
            "reason":review["reason"],"review_sha256":sha256(path.read_bytes()).hexdigest(),
            "actual_provider_requests":len(terminals),"previous_agent_seconds":elapsed,"meter_path":str(meter)}


def reviewed_infrastructure(job,directory,trial,record):
    """Allow only an explicit hash-bound review of an unsealed infra attempt.

    This is not an automated retry policy. A timely submitted Boolean is never
    invalidated. Keep original consumed tokens in a separate diagnostic meter.
    """
    path=job/"private/reviewed-infrastructure.json"
    if not path.is_file():return None
    review=json.loads(path.read_text())
    if review.get("schema")!="memebench-reviewed-infrastructure-v1":raise ValueError("Invalid infrastructure review schema")
    items=[r for r in review.get("reviewed",[]) if r.get("trial_id")==trial["id"] and r.get("item")==record["item"]]
    if not items:return None
    if len(items)!=1:raise ValueError("Duplicate infrastructure review")
    r=items[0]
    if r.get("reason")=="shared_reader_concurrent_stall":
        return reviewed_reader_stall(job,directory,trial,record,r,path)
    from tasks._harbor.provider_recovery import REVIEWED_TOOL_TRANSPORT_REASON, reviewed_tool_transport_failure
    if r.get("reason")==REVIEWED_TOOL_TRANSPORT_REASON:
        return reviewed_tool_transport_failure(job,directory,trial,record,r,path)
    if r.get("reason")!="early_transport_timeout_then_stalled_mcp_activation":raise ValueError("Unsupported infrastructure review reason")
    next_trial=r["next_trial"]
    if not re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",next_trial):raise ValueError("Invalid reviewed next trial")
    required={f"{directory.name}/result.json",f"{directory.name}/agent/inference.json",
              f"{directory.name}/artifacts/evidence/result.json",f"{directory.name}/artifacts/evidence/provider.jsonl",
              f"{directory.name}/artifacts/evidence/query-audit.jsonl",f"{next_trial}/result.json",
              "stopped.json","private/mcp-evidence/active.json","private/mcp-evidence/activate.json"}
    if set(r["artifact_hashes"])!=required or any(sha256((job/f).read_bytes()).hexdigest()!=h for f,h in r["artifact_hashes"].items()):
        raise ValueError("Reviewed infrastructure source evidence changed")
    receipt=participant_receipt(directory)
    failures=[leaf for d in (receipt or {}).get("diagnostics",[]) for leaf in d.get("leaves",[]) if leaf.get("category")=="timeout"]
    phase=trial.get("agent_execution") or {}; elapsed=(_instant(phase["finished_at"])-_instant(phase["started_at"])).total_seconds()
    next_result=json.loads((job/next_trial/"result.json").read_text()); stopped=json.loads((job/"stopped.json").read_text())
    old=json.loads((job/"private/mcp-evidence/active.json").read_text()); requested=json.loads((job/"private/mcp-evidence/activate.json").read_text())
    provider=[json.loads(l) for l in (directory/"artifacts/evidence/provider.jsonl").read_text().splitlines()]
    terminals=[e for e in provider if e.get("event") in ("response.completed","response.done","response.incomplete","response.failed")]
    if (record.get("status")!="unanswered" or record.get("follow") is not None or record.get("submitted_at") is not None or not receipt or
        len(failures)<1 or not 0<elapsed<SECONDS or r.get("decision")!="invalid_infrastructure_diagnostic_retry_once" or
        next_result.get("agent_execution") is not None or "MCP new case not ready" not in (next_result.get("exception_info") or {}).get("exception_message","") or
        stopped.get("trial")!=next_trial or old!={"item":record["item"],"trial":directory.name} or requested!={"item":record["item"]+1,"trial":next_trial} or
        not terminals or len(terminals)!=r["actual_provider_requests"] or any(e.get("status")!=200 for e in provider if e.get("event")=="http") or
        (job/next_trial/"artifacts/evidence/provider.jsonl").exists()):
        raise ValueError("Infrastructure review lacks a matching unsealed attempt and stalled next activation")
    return {"item":record["item"],"job":job.name,"trial":directory.name,"trial_id":trial["id"],
            "reason":r["reason"],"review_sha256":sha256(path.read_bytes()).hexdigest(),
            "actual_provider_requests":len(terminals),"previous_agent_seconds":elapsed,
            "meter_path":str(directory/"artifacts/evidence/provider.jsonl")}


def reviewed_host_swap(job,directory,trial):
    """Check the hash-bound historical host observation, never rewrite cgroup receipts."""
    path=job/"private/resource-swap-review.json"
    if not path.is_file():return None
    review=json.loads(path.read_text())
    if review.get("schema")!="memebench-no-host-swap-review-v1":raise ValueError("Invalid swap review")
    digest=review["resource_sha256"].get(directory.name)
    if digest is None:return None
    if sha256((directory/"resources.json").read_bytes()).hexdigest()!=digest:
        raise ValueError("Original resource receipt changed")
    evidence=job/"private/no-host-swap-evidence.json"
    if sha256(evidence.read_bytes()).hexdigest()!=review["evidence_sha256"]:
        raise ValueError("Historical swap evidence changed")
    observed=json.loads(evidence.read_text())
    if (observed.get("swap_total_bytes_at_review")!=0 or observed.get("active_swap_units")!=0 or
        observed.get("kernel_swap_events")!=[]):
        raise ValueError("Host swap was not verified unavailable")
    samples=observed["samples"]
    moments=[_instant(row["at"]) for row in samples]
    if (not moments or moments!=sorted(moments) or any(row["free_kib"] or row["used_kib"] for row in samples)
        or any((b-a).total_seconds()>900 for a,b in zip(moments,moments[1:]))):
        raise ValueError("Historical swap samples not continuously zero")
    phase=trial.get("agent_execution") or {}
    if not phase or not moments[0]<=_instant(phase["started_at"])<=_instant(phase["finished_at"])<=moments[-1]:
        raise ValueError("Trial not covered by historical zero-swap samples")
    return 0


def provider_fault_diagnostic(text):
    return any(f'"reason": "{reason}"' in text for reason in
               ("provider_error","sdk_turn_failed","sdk_event_stream_failed"))


def native_ws_unsealed_failure(rows, requested, diagnostic):
    """One actual native Pi WebSocket error, without a fabricated HTTP response."""
    terms=[x for x in rows if x.get("event") in ("response.completed","response.done")]
    if not terms or not exact_provider_models(terms,requested) or len(rows)!=len(terms)+1:
        return False
    error=rows[-1]
    return (error.get("event")=="provider_error"
            and error.get("error_code") in {"other","server_error","internal_server_error","service_unavailable","overloaded"}
            and isinstance(error.get("request"),str)
            and len({x.get("request") for x in rows})==len(rows)
            and all(x.get("status")=="completed" and x.get("usage") for x in terms)
            and '"layer": "provider_completion"' in diagnostic
            and '"stop_reason": "error"' in diagnostic and '"terminal_event": "error"' in diagnostic
            and '"http_status": null' in diagnostic and '"signal_aborted": false' in diagnostic
            and provider_fault_diagnostic(diagnostic))


def reviewed_provider_failure(job,directory,trial,record):
    """Retain one explicitly reviewed upstream failed terminal separately from scoring."""
    path=job/"private/provider-infrastructure-review.json"
    if not path.is_file():return None
    r=json.loads(path.read_text())
    if r.get("schema")!="memebench-provider-failure-review-v1":raise ValueError("Invalid provider review")
    if r.get("trial_id")!=trial["id"] or r.get("item")!=record["item"]:return None
    next_trial=r["next_trial_cancelled_before_agent"]
    if next_trial is not None and not re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",next_trial):raise ValueError("Invalid reviewed trial")
    relative=directory.name+"/artifacts/evidence/"
    required={directory.name+"/result.json",directory.name+"/resources.json",directory.name+"/agent/diagnostic.txt",
              directory.name+"/agent/exit-code.txt",relative+"result.json",relative+"provider.jsonl",
              relative+"query-events.jsonl",relative+"query-audit.jsonl","stopped.json"}
    from tasks._harbor.rate_limit_recovery import REASON, reviewed_status, valid_429, empty_successor_files
    rate=r.get("reason")==REASON
    empty_next=rate and r.get("next_trial_pre_agent_empty") is True
    if next_trial is not None:
        if empty_next:required.update(str(f.relative_to(job)) for f in empty_successor_files(job,next_trial))
        else:required.add(next_trial+"/result.json")
    if set(r["artifact_hashes"])!=required or any(sha256((job/f).read_bytes()).hexdigest()!=h for f,h in r["artifact_hashes"].items()):
        raise ValueError("Original provider failure evidence changed")
    meter=job/(relative+"provider.jsonl")
    rows=[json.loads(l) for l in meter.read_text().splitlines()]
    terms=[x for x in rows if x["event"] in ("response.completed","response.done","response.incomplete","response.failed")]
    next_result=json.loads((job/next_trial/"result.json").read_text()) if next_trial is not None and not empty_next else {}
    diagnostics=(directory/"agent/diagnostic.txt").read_text()
    requested=json.loads((job/"batch-plan.json").read_text()).get("requested_model","gpt-6-luna")
    ws = r.get("reason")=="upstream_native_ws_error_without_terminal"
    valid = (r.get("actual_http_requests")==0 and r.get("observed_provider_attempts")==len(rows)
             and native_ws_unsealed_failure(rows,requested,diagnostics)) if ws else (
             r.get("reason")=="upstream_http_200_response_failed_terminal"
             and bool(terms) and terms[-1]["event"]=="response.failed"
             and terms[-1].get("status")=="failed" and terms[-1].get("usage")=={}
             and len(terms)==r["actual_http_requests"]
             and all(x.get("status")==200 for x in rows if x["event"]=="http")
             and exact_provider_models(terms,requested) and provider_fault_diagnostic(diagnostics))
    if rate:
        reviewed_status(job,r,trial)
        valid=valid_429(rows,requested,diagnostics,receipt=r)
    if (record["status"]!="unanswered" or record.get("follow") is not None or record.get("submitted_at") is not None
        or r.get("decision")!="invalid_infrastructure_diagnostic_retry_once"
        or r.get("failed_terminal_usage")!="not_reported" or not valid
        or next_result.get("agent_execution") is not None):
        raise ValueError("Missing matching unsealed upstream failed terminal evidence")
    phase=trial["agent_execution"]
    return {"item":record["item"],"job":job.name,"trial":directory.name,"trial_id":trial["id"],
            "reason":r["reason"],"review_sha256":sha256(path.read_bytes()).hexdigest(),
            "actual_provider_requests":len(rows) if ws else r["actual_http_requests"] if rate else len(terms),"previous_agent_seconds":(_instant(phase["finished_at"])-_instant(phase["started_at"])).total_seconds(),
            "meter_path":str(meter),"failed_terminal_usage":"not_reported"}


PROJECTION_KEYS=("evidence_projection","evidence_projection_sha256")


def check_projection(plan, receipt):
    selected={key:plan[key] for key in PROJECTION_KEYS if key in plan}
    observed={key:receipt[key] for key in PROJECTION_KEYS if key in receipt}
    if any(plan.get(k)!=receipt.get(k) for k in ("signal_identity_policy","signal_metadata_proof_sha256")):
        raise ValueError("Initial signal metadata policy differs from the native plan")
    if plan.get("server_roster_admission_sha256")!=receipt.get("server_roster_admission_sha256"):
        raise ValueError("MCP server roster receipt differs from the native plan")
    if selected!=observed or (selected and len(selected)!=len(PROJECTION_KEYS)):
        raise ValueError("MCP evidence projection differs from the native plan")
    return selected


def exact_provider_models(rows,requested):
    models={row.get("model") for row in rows}
    return len(models)==1 and all(isinstance(m,str) and (m==requested or m.startswith(requested+"-20")) for m in models)


def verified_server_admission(job, roster, plan):
    """Bind an actual native cohort/recovery to its original server-authored queue."""
    if plan.get("roster_origin")!="mcp-server":
        if plan.get("server_roster_admission_sha256") is not None:
            raise ValueError("Unexpected server admission on legacy roster")
        return None
    from tasks._harbor.server_roster import read_admission
    env={"MEME_ROSTER_ORIGIN":"server","MEME_ROSTER_COMMIT":roster["commit"],
         "MEME_ROSTER":str(job/"private"),"MEME_JOB_EVIDENCE":str(job/"private/mcp-evidence"),
         "MEME_SEED":str(roster["seed"]),"MEME_SIZE":str(roster["size"]),
         "MEME_PAPER_SAMPLE":"1" if roster["paper_only"] else "0",
         "MEME_ROSTER_SHA256":plan["roster_sha256"]}
    proof=read_admission(env,"copy_trading_zeroshot")
    digest=env["MEME_SERVER_ROSTER_ADMISSION_SHA256"]
    if digest!=plan["server_roster_admission_sha256"] or proof["dataset"]!=roster["dataset"] or plan.get("dataset")!=roster["dataset"]:
        raise ValueError("Original server roster admission or input release differs")
    return digest


def read_verified_prior(jobs, roster, entry, *, current_commit):
    """Extract only matching, sealed, resource-verified native trials.
    A timely sealed answer that needs grader repair blocks duplicate inference.
    A later copied receipt from another ordinal is not evidence of execution.
    """
    from tasks._harbor.resources import verified
    raw=encoded(roster)+b"\n"
    digest=sha256(raw).hexdigest()
    cfg=json.loads((ROOT/entry).read_text())
    expected_auth_mode=cfg.get("auth_mode","subscription_oauth")
    expected={c["item"]:{**c,"release":roster["release"]} for c in roster["cases"]}
    rows,details,models,invalidated={},[],set(),[]
    prior_projection=None
    prior_admission=[]
    for job in jobs:
        if (job/"private/roster.json").read_bytes()!=raw:
            raise ValueError("Prior roster differs byte-for-byte")
        plan=json.loads((job/"batch-plan.json").read_text())
        prior_admission.append(verified_server_admission(job,roster,plan))
        if len(set(prior_admission))!=1:raise ValueError("Mixed MCP server roster admissions")
        projection={key:plan[key] for key in PROJECTION_KEYS if key in plan}
        if prior_projection is None:prior_projection=projection
        if projection!=prior_projection:raise ValueError("Mixed evidence projection across resumed jobs")
        if plan["queue_sha256"]!=roster["queue_sha256"] or plan["roster_sha256"]!=digest:
            raise ValueError("Prior plan differs from the sealed roster")
        from tasks._harbor.rate_limit_recovery import source_equivalence, exact_original, REASON
        if source_equivalence(plan["commit"],current_commit,entry):
            exact_original(job)
            if json.loads((job/"private/provider-infrastructure-review.json").read_text()).get("reason")!=REASON:
                raise ValueError("Missing explicit reviewed historical recovery")
        verify_resume_revision(roster["commit"],plan["commit"],entry)
        verify_resume_revision(plan["commit"],current_commit,entry)
        native=json.loads((job/"native-job-input.json").read_text())["agents"]
        if (len(native)!=1 or native[0].get("model_name")!=cfg["model"] or
                native[0].get("kwargs",{}).get("harness")!=cfg["harness"]):
            raise ValueError("Prior job is a different model/harness")
        for directory in sorted(job.glob("case-*__*")):
            match=re.match(r"case-(\d+)__",directory.name)
            if not match:continue
            i=int(match.group(1))
            ev=directory/"artifacts/evidence/result.json"
            result_path=directory/"result.json"
            if not ev.is_file():continue
            record=json.loads(ev.read_text())
            if record.get("item")!=i:
                continue  # stale copied prior-case artifact is not execution
            check_projection(plan,record)
            if i not in expected or record.get("roster_sha256")!=digest or record.get("sample_id")!=expected[i]["sample_id"]:
                raise ValueError("Prior artifact identity/roster mismatch")
            if not result_path.is_file():
                if record.get("status")=="submitted":raise ValueError("Prior sealed answer needs native phase recovery; do not rerun")
                continue
            result=json.loads(result_path.read_text())
            invalid=reviewed_infrastructure(job,directory,result,record) or reviewed_provider_failure(job,directory,result,record)
            if invalid is not None:
                invalidated.append(invalid)
                continue
            try:
                meter=directory/"artifacts/evidence/provider.jsonl"
                observed=[json.loads(line) for line in meter.read_text().splitlines()]
                historical=reviewed_legacy_no_answer(job,directory,result,record,observed)
                noanswer=historical or participant_receipt(directory,expected_auth_mode,harness=cfg["harness"],model=cfg["model"],block_policy=plan.get("provider_block_policy"))
                row=reconcile_trial(result,record,timeout=SECONDS,expected=expected[i],synthetic=False,
                                    participant_no_answer=noanswer,reviewed_legacy=bool(historical),expected_auth_mode=expected_auth_mode)
                if plan.get("evaluation_protocol") in ("local-query-artifact-native-direct-pnl-v4","local-query-artifact-native-direct-pnl-v5"):
                    prompt_receipt=json.loads((directory/"agent/task-instruction.json").read_text())
                    if any(prompt_receipt.get(k)!=plan.get(k) for k in ("task_instruction_version","task_instruction_sha256")):
                        raise ValueError("Prior trial used a different task instruction")
                    if row["status"]=="answered":
                        actual=json.loads((directory/"agent/inference.json").read_text())
                        if actual.get("task_instruction_sha256")!=prompt_receipt["task_instruction_sha256"] or actual.get("auth_mode")!=expected_auth_mode:
                            raise ValueError("Prior answer lacks task instruction consumption proof")
                reward=(result.get("verifier_result") or {}).get("rewards")
                resource=json.loads((directory/"resources.json").read_text())
                if not verified(resource,reviewed_host_swap_total_bytes=reviewed_host_swap(job,directory,result)) or any(v.get("kernel_cgroup") is None for v in resource.values()):
                    raise ValueError("Prior trial's cgroup receipt missing or invalid")
                if not historical and (reward is None or reward.get("scored_cases")!=int(record["status"]=="submitted")):
                    raise ValueError("Prior native verifier missing")
                returned={r.get("model") for r in observed if r.get("event") in ("response.completed","response.done","response.incomplete")}
                if row["status"]=="answered" or (row["status"]=="no_answer" and row.get("no_answer_reason") not in ("adapter_timeout","provider_blocked")):
                    if plan.get("evaluation_protocol") in ("local-query-artifact-native-direct-v3","local-query-artifact-native-direct-pnl-v4","local-query-artifact-native-direct-pnl-v5"):
                        from tasks._harbor.meter import summarize,identity_evidence
                        identity_evidence(summarize([meter]),cfg["harness"],cfg["model"])
                    elif not returned or not all(isinstance(m,str) and (m=="gpt-6-luna" or m.startswith("gpt-6-luna-20")) for m in returned):
                        raise ValueError("Prior provider identity absent or mismatched")
            except (OSError,ValueError,KeyError,TypeError):
                if (record.get("status")=="submitted" or participant_receipt(directory,expected_auth_mode,harness=cfg["harness"],model=cfg["model"],block_policy=plan.get("provider_block_policy")) or
                    (job/"private/reviewed-no-answer.json").exists() and i in
                    {r["item"] for r in json.loads((job/"private/reviewed-no-answer.json").read_text()).get("reviewed",[])}):
                    raise ValueError(f"Prior ordinal {i} has a sealed answer requiring verifier recovery; do not rerun")
                continue
            if i in rows:raise ValueError("Duplicate verified ordinal in recovery chain")
            row["auth_mode"]=expected_auth_mode
            rows[i]=row
            models.update({m for m in returned if isinstance(m,str)} if row.get("no_answer_reason")=="provider_blocked" else returned)
            details.append({"item":i,"status":row["status"],"trial_id":result["id"],
                            "evidence_sha256":sha256(ev.read_bytes()).hexdigest(),
                            "execution_commit":plan["commit"],"job":job.name,
                            **({"no_answer_reason":row["no_answer_reason"],"legacy_uncertain":row["legacy_uncertain"],
                                "native_verifier":"original_exception" if row["legacy_uncertain"] else "unanswered_skip"}
                               if row["status"]=="no_answer" else {})})
    if len(models)>1:raise ValueError("Mixed model revisions across resumed jobs")
    return rows,details,models,invalidated


def prepare_resume(previous, output, entry, shared, examples, seed, size, current_commit, paper_only=True):
    jobs=prior_jobs(previous)
    raw=(jobs[0]/"private/roster.json").read_bytes()
    roster=json.loads(raw)
    if (roster["seed"],roster["size"],roster["paper_only"])!=(seed,size,paper_only):
        raise ValueError("Resume must retain the original seed, size and sample scope")
    verify_resume_revision(roster["commit"],current_commit,entry)
    first_plan=json.loads((jobs[0]/"batch-plan.json").read_text())
    if first_plan.get("roster_origin")=="mcp-server":
        from .release import verify_files,dataset_identity
        from tasks._harbor.server_roster import ADMISSION
        verified_server_admission(jobs[0],roster,first_plan)
        if roster["dataset"]!=dataset_identity(verify_files(shared,examples)):
            raise ValueError("Resume input release changed")
    elif encoded(preflight(shared,examples,roster["commit"],seed,size,paper_only))+b"\n"!=raw:
        raise ValueError("Preflight no longer reproduces the original exact roster")
    rows,details,models,invalidated=read_verified_prior(jobs,roster,entry,current_commit=current_commit)
    atomic_json(output,roster)
    if first_plan.get("roster_origin")=="mcp-server":
        evidence=output.parent/"mcp-evidence";evidence.mkdir(mode=0o700)
        original=jobs[0]/"private/mcp-evidence"/ADMISSION
        atomic_json(evidence/ADMISSION,json.loads(original.read_bytes()))
        if sha256((evidence/ADMISSION).read_bytes()).hexdigest()!=first_plan["server_roster_admission_sha256"]:
            raise ValueError("Server admission proof changed during continuation")
    resume={"prior_jobs":[str(j) for j in jobs],"retained":sorted(rows),
            "missing":[i for i in range(1,size+1) if i not in rows],
            "models":sorted(models),"execution_lineage":sorted(details,key=lambda r:r["item"]),"invalidated_infrastructure_attempts":invalidated}
    atomic_json(output.parent/"resume.json",resume)
    return {"retained":len(rows),"missing":len(resume["missing"]),"queue_sha256":roster["queue_sha256"],"models":sorted(models)}



def reviewed_current_resources(job, profile):
    """Verify a completed old observer's raw profile without rewriting it.

    Only the independently reviewed no-host-swap measurement discrepancy can
    repair a false job-level resource verdict. Every dispatched trial must have
    a matching raw individual receipt and correct actual CPU/RAM ceilings.
    """
    from tasks._harbor.resources import verified
    if not (job/"private/resource-swap-review.json").is_file():
        raise ValueError("Resource profiles not verified")
    plan=json.loads((job/"batch-plan.json").read_text())
    expected={c["item"] for c in plan["cases"]}
    trials=profile.get("trials",{})
    if plan.get("synthetic") or profile.get("expected_trials")!=len(expected) or len(trials)!=len(expected):
        raise ValueError("Resource receipt count does not match native job")
    seen=set()
    reviewed=0
    for name, observed in trials.items():
        match=re.fullmatch(r"case-(\d+)__[a-zA-Z0-9]+",name)
        if not match:raise ValueError("Invalid resource trial name")
        item=int(match[1]);directory=job/name
        native=json.loads((directory/"result.json").read_text())
        individual=json.loads((directory/"resources.json").read_text())
        if item not in expected or item in seen or observed!=individual or any(v.get("kernel_cgroup") is None for v in individual.values()):
            raise ValueError("Missing, duplicate or inconsistent actual resource receipt")
        seen.add(item)
        historical=reviewed_host_swap(job,directory,native)
        if not verified(individual,reviewed_host_swap_total_bytes=historical):
            raise ValueError("Actual resource ceiling mismatch")
        if not verified(individual) and historical==0:reviewed+=1
    if seen!=expected or reviewed==0:
        raise ValueError("No evidence that false resource verdict was exclusively the host-swap measurement")
    return {"kind":"historical_no_host_swap","raw_resource_profile_sha256":sha256((job/"resources.json").read_bytes()).hexdigest(),
            "review_sha256":sha256((job/"private/resource-swap-review.json").read_bytes()).hexdigest(),
            "verified_trials":len(seen),"historically_reviewed_trials":reviewed}



def reconcile_job(job, ordinals, *, roster=None, synthetic=False, entry=None, shared=None, examples=None,
                  seed=SEED, size=COUNT):
    """Require one resource-verified trial per dispatched ordinal before aggregation."""
    job = Path(job)
    profile = json.loads((job / "resources.json").read_text())
    plan_path=job/"batch-plan.json"
    plan=json.loads(plan_path.read_text()) if plan_path.is_file() else {}
    expected_auth_mode="subscription_oauth"
    if not synthetic and entry is not None:
        check_projection(plan,entry["system"])
        expected_auth_mode=json.loads((ROOT/entry["configuration"]).read_text()).get("auth_mode","subscription_oauth")
        if entry["system"]["auth_mode"]!=expected_auth_mode or plan.get("auth_mode","subscription_oauth")!=expected_auth_mode:
            raise ValueError("Native authentication profile differs from job and system receipt")
    resource_review=None
    if not profile["resource_limits_verified"]:
        if synthetic:raise ValueError("Resource profiles not verified")
        resource_review=reviewed_current_resources(job,profile)
    if synthetic:
        expected = {i: {"item": i, "sample_id": synthetic_id(seed,size,i)[0], "release": None} for i in ordinals}
    else:
        verified_server_admission(job,roster,plan)
        seed, size = roster["seed"], roster["size"]
        if ordinals != list(range(1,size+1)):
            raise ValueError("Real aggregation requires the complete requested queue")
        expected = {c["item"]: {**c, "release": roster["release"]} for c in roster["cases"]}
    resume=job/"private"/"resume.json"
    if resume.is_file() and not synthetic:
        prior=json.loads(resume.read_text())
        execution_commit=json.loads((job/"batch-plan.json").read_text())["commit"]
        rows,details,prior_models,invalidated=read_verified_prior([Path(p) for p in prior["prior_jobs"]],roster,
                                             entry["configuration"],current_commit=execution_commit)
        if invalidated!=prior.get("invalidated_infrastructure_attempts",[]):raise ValueError("Infrastructure review changed after resume")
        if prior_models and prior_models!={entry["system"]["returned_model"]}:
            raise ValueError("Provider returned a different model revision after recovery")
    else:
        rows, details = {}, []
        execution_commit=roster["commit"] if not synthetic else None
    for directory in job.glob("*__*"):
        if not (directory / "result.json").is_file() or not (directory / "config.json").is_file():
            continue
        result = json.loads((directory / "result.json").read_text())
        ev = directory / "artifacts/evidence/result.json"
        record = json.loads(ev.read_text())
        check_projection(plan,record)
        i = record["item"]
        if i not in ordinals or i in rows or record["seed"] != seed or record["size"] != size:
            raise ValueError("Unexpected or duplicate case receipt")
        if not synthetic and record["roster_sha256"] != sha256((job/"private/roster.json").read_bytes()).hexdigest():
            raise ValueError("Trial belongs to another roster")
        reward = (result.get("verifier_result") or {}).get("rewards")
        if reward is None or reward["scored_cases"] != int(record["status"] == "submitted"):
            raise ValueError("Missing or inconsistent native verifier receipt")
        if not (directory / "resources.json").is_file():
            raise ValueError("Missing individual trial resource receipt")
        timeout = 8 if synthetic and i == 3 else SECONDS
        rows[i] = reconcile_trial(result, record, timeout=timeout, expected=expected[i], synthetic=synthetic,
                                  participant_no_answer=None if synthetic else participant_receipt(directory,expected_auth_mode,harness=entry["system"]["harness"],model=entry["system"]["requested_model"],block_policy=plan.get("provider_block_policy")),expected_auth_mode=expected_auth_mode)
        exit_code = directory/"agent/exit-code.txt"
        if exit_code.is_file() and exit_code.read_text().strip() != "0" and rows[i]["status"] != "timeout":
            raise ValueError("Agent exit was not successful")
        if not synthetic:
            meter=directory/"artifacts/evidence/provider.jsonl"
            observed=[json.loads(line) for line in meter.read_text().splitlines()]
            returned={r.get("model") for r in observed if r.get("event") in ("response.completed","response.done","response.incomplete")}
            if rows[i]["status"]=="answered" or (rows[i]["status"]=="no_answer" and rows[i].get("no_answer_reason") not in ("adapter_timeout","provider_blocked")):
                if entry["system"].get("evaluation_protocol") in ("local-query-artifact-native-direct-v3","local-query-artifact-native-direct-pnl-v4","local-query-artifact-native-direct-pnl-v5"):
                    from tasks._harbor.meter import summarize,identity_evidence
                    identity_evidence(summarize([meter]),entry["system"]["harness"],entry["system"]["requested_model"])
                elif not returned or not all(isinstance(m,str) and (m=="gpt-6-luna" or m.startswith("gpt-6-luna-20")) for m in returned):
                    raise ValueError("Answered trial lacks exact Luna identity")
            if entry["system"].get("evaluation_protocol") in ("local-query-artifact-native-direct-pnl-v4","local-query-artifact-native-direct-pnl-v5"):
                prompt_receipt=json.loads((directory/"agent/task-instruction.json").read_text())
                if any(prompt_receipt.get(k)!=entry["system"].get(k) for k in ("task_instruction_version","task_instruction_sha256")):
                    raise ValueError("Trial used a different task instruction")
                if rows[i]["status"]=="answered":
                    actual=json.loads((directory/"agent/inference.json").read_text())
                    if actual.get("task_instruction_sha256")!=prompt_receipt["task_instruction_sha256"] or actual.get("auth_mode")!=expected_auth_mode:
                        raise ValueError("Missing first task block consumption proof")
            rows[i]["auth_mode"]=expected_auth_mode
        details.append({"item": i, "status": rows[i]["status"], "trial_id": result["id"],
                        "evidence_sha256": sha256(ev.read_bytes()).hexdigest(),
                        "execution_commit":execution_commit,"job":job.name,
                        **({"no_answer_reason":rows[i]["no_answer_reason"],"legacy_uncertain":False,
                            "native_verifier":"unanswered_skip"} if rows[i]["status"]=="no_answer" else {})})
    if set(rows) != set(ordinals):
        raise ValueError("Incomplete batch: " + str(len(rows)) + "/" + str(len(ordinals)))
    ledger = [rows[i] for i in ordinals]
    private = job / "private"
    private.mkdir(mode=0o700, exist_ok=True)
    if not synthetic:
        # Use the original committed scorer, not Harbor's mean reward.
        from .score_run import evaluate
        from .release import dataset_identity
        if entry is None or "system" not in entry:
            raise ValueError("A verified provider/harness identity is required for ranking")
        configuration = Path(entry["configuration"])
        metadata = {
            "schema_version": "memebench.copy_trading.contribution.v1", "task": "copy_trading",
            "code_commit": execution_commit, "dataset": roster["dataset"],
            "queue": {"seed": seed, "count": size, "paper_only": roster["paper_only"]},
            "configuration": {"path": str(configuration), "sha256": sha256((ROOT/configuration).read_bytes()).hexdigest()},
            "protocol": {"prediction": "follow-bool-v1", "scoring": "wallet-coin-replay-gross-buy-v1",
                         "web_search": False, "point_in_time_tools": True},
            "system": entry["system"],
        }
        result, _ = evaluate(shared, ledger, metadata, task_dataset=examples,
                             release_commit=roster["commit"] if resume.is_file() else None)
        atomic_json(job/"aggregate.json", result)
        metrics = result["metrics"]
    else:
        from .score_run import replay_metrics
        records = []
        for row in ledger:
            _, _, score = synthetic_case(row["item"], shared, examples, seed, size)
            score["sample_id"] = bytes.fromhex(score["sample_id"])
            records.append((row["sample_id"], row["follow"], score))
        metrics, _ = replay_metrics(records)
    atomic_json(private/"decisions.json", ledger)
    summary = {"synthetic": synthetic, "leaderboard_eligible": False, "official_cohort": not synthetic and roster["release"] is not None,
               "seed": seed, "size": size, "scored_cases": len(ledger), "metrics": metrics,
               "status_counts": {status: sum(r["status"] == status for r in ledger) for status in ("answered", "timeout", "no_answer")},
               "cases": sorted(details, key=lambda d: d["item"]),
               "ledger_sha256": sha256((private/"decisions.json").read_bytes()).hexdigest()}
    if "provider_block_policy" in plan:
        from tasks._harbor.provider_block import POLICY
        if plan["provider_block_policy"]!=POLICY:raise ValueError("Unknown provider block policy")
        blocked=[r["item"] for r in ledger if r.get("no_answer_reason")=="provider_blocked"]
        summary["provider_block_policy"]=POLICY
        summary["provider_blocked"]={"count":len(blocked),"ordinals":blocked,"score_treatment":"no_answer_zero_trade"}
    elif any(r.get("no_answer_reason")=="provider_blocked" for r in ledger):
        raise ValueError("Historical policy cannot accept provider blocks")
    summary.update({key:plan[key] for key in (*PROJECTION_KEYS,"signal_identity_policy","signal_metadata_proof_sha256","server_roster_admission_sha256","roster_origin") if key in plan})
    if plan.get("historical_recovery_review_sha256"):
        summary["historical_recovery_source"]={key:plan[key] for key in (
            "commit","agent_source_commit","agent_source_sha256","agent_image_id",
            "historical_recovery_original_job","historical_recovery_review_sha256",
            "historical_recovery_clean_mcp_source","mcp_source_commit")}
    if not synthetic and entry["system"].get("evaluation_protocol") in ("local-query-artifact-native-v2","local-query-artifact-native-direct-v3","local-query-artifact-native-direct-pnl-v4","local-query-artifact-native-direct-pnl-v5"):
        from tasks._harbor.meter import summarize
        summary["evaluation_protocol"]=entry["system"]["evaluation_protocol"]
        for k in ("task_instruction_version","task_instruction_sha256"):
            if k in entry["system"]:summary[k]=entry["system"][k]
        meter_paths=list(job.glob("*__*/artifacts/evidence/provider.jsonl"))
        if resume.is_file():
            for prior_job in json.loads(resume.read_text())["prior_jobs"]:
                meter_paths.extend(Path(prior_job).glob("*__*/artifacts/evidence/provider.jsonl"))
        if resume.is_file() and invalidated:
            invalid_meters={Path(r["meter_path"]) for r in invalidated}
            summary["invalidated_infrastructure_attempts"]=[{k:v for k,v in r.items() if k!="meter_path"} for r in invalidated]
            summary["infrastructure_attempt_usage"]=summarize(invalid_meters)
            meter_paths=[p for p in meter_paths if p.resolve() not in invalid_meters]
        summary["provider_usage"]=summarize(meter_paths)
    if resource_review is not None:
        summary["resource_review"]=resource_review
    unresolved=[d["item"] for d in details if d.get("no_answer_reason")=="legacy_unclassified_codex_failure"]
    if unresolved:
        summary["unclassified_runtime_no_answer"]={"ordinals":sorted(unresolved),"count":len(unresolved),
            "native_verifier":"original_exception","score_treatment":"no_answer_zero_trade",
            "sensitivity_excluding_unresolved":{"case_count":size-len(unresolved),
                "realized_pnl_usd":metrics["realized_pnl_usd"],"gross_buy_usd":metrics["gross_buy_usd"],
                "return_pct":metrics["return_pct"]}}
    if resume.is_file():
        summary["roster_commit"]=roster["commit"]
        summary["resumed"]=True
        summary["execution_commits"]=sorted({row["execution_commit"] for row in details})
    atomic_json(job/"batch-result.json", summary)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    q = sub.add_parser("preflight")
    q.add_argument("--shared", type=Path, required=True)
    q.add_argument("--examples", type=Path, required=True)
    q.add_argument("--commit", required=True)
    q.add_argument("--output", type=Path, required=True)
    q.add_argument("--seed", type=int, default=SEED)
    q.add_argument("--size", type=int, default=COUNT)
    q.add_argument("--paper-sample", action=argparse.BooleanOptionalAction,default=True)
    q = sub.add_parser("resume-plan")
    q.add_argument("--previous",type=Path,required=True)
    q.add_argument("--output",type=Path,required=True)
    q.add_argument("--entry",type=str,required=True)
    q.add_argument("--shared",type=Path,required=True)
    q.add_argument("--examples",type=Path,required=True)
    q.add_argument("--seed",type=int,required=True)
    q.add_argument("--size",type=int,required=True)
    q.add_argument("--commit",required=True)
    q.add_argument("--paper-sample", action=argparse.BooleanOptionalAction,default=True)
    q = sub.add_parser("reconcile")
    q.add_argument("--job", type=Path, required=True)
    q.add_argument("--ordinals", required=True)
    q.add_argument("--shared", type=Path, required=True)
    q.add_argument("--examples", type=Path, required=True)
    q.add_argument("--synthetic", action="store_true")
    q.add_argument("--seed", type=int, default=SEED)
    q.add_argument("--size", type=int, default=COUNT)
    q.add_argument("--entry", type=Path)
    a = p.parse_args()
    if a.command == "preflight":
        if subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip() != a.commit:
            p.error("Commit no longer matches checkout")
        doc = preflight(a.shared, a.examples, a.commit, a.seed, a.size,a.paper_sample)
        atomic_json(a.output, doc)
        print(json.dumps({"cases": a.size, "seed": a.seed, "queue_sha256": doc["queue_sha256"],
                          "metadata_sha256": (doc["release"] or {}).get("metadata_sha256"), "model_calls": 0}))
    elif a.command=="resume-plan":
        if subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()!=a.commit:
            p.error("Commit no longer matches checkout")
        print(json.dumps(prepare_resume(a.previous,a.output,a.entry,a.shared,a.examples,a.seed,a.size,a.commit,a.paper_sample),sort_keys=True))
    else:
        ordinals = [int(i) for i in a.ordinals.split(",")]
        roster = None if a.synthetic else json.loads((a.job/"private/roster.json").read_text())
        entry = json.loads(a.entry.read_text()) if a.entry else None
        print(json.dumps(reconcile_job(a.job, ordinals, synthetic=a.synthetic, roster=roster, entry=entry,
                                       shared=a.shared, examples=a.examples, seed=a.seed, size=a.size), sort_keys=True))


if __name__ == "__main__":
    main()
