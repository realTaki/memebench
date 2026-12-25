"""Host-only bounded recovery of a proven upstream failed terminal.

No native harness retry is altered. Re-run only an unresolved case, once,
after native Harbor and its MCP sidecar have fully stopped.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from tasks._harbor.meter import summarize
from tasks._harbor.resources import verified
from tasks.copy_trading_zeroshot.harbor_batch import prior_jobs, atomic_json, _instant, provider_fault_diagnostic, exact_provider_models, native_ws_unsealed_failure

REVIEWED_TOOL_TRANSPORT_REASON="native_tool_transport_read_error_after_completed_provider"
_REVIEWED_TRANSPORT_SOURCE={
    "tasks/copy_trading_zeroshot/harbor_batch.py": ("fd927bfd4981a3e3e9e32736333551d75d6164bb07a27503881bb509acbdf953", "ffc1c9879196d0b396bd5f1c1b4607910a8d8c0e4cd019ccbec82559ee08183b"),
    "tasks/copy_trading_zeroshot/evaluation_identity.py": ("4f9777744e878c8076e978aaed7f221887c73bf5d99b63404752d59bb8895d99", "c2f4df48e310af2d89500f62130251a6d57494c1c6dc330b438083ae0c006d9c"),
}

def reviewed_transport_source_transition(root, original, current):
    """Only the two exact raw host-receipt migration blobs, not arbitrary diffs."""
    try:
        for path,(before,after) in _REVIEWED_TRANSPORT_SOURCE.items():
            blobs=[subprocess.check_output(["git","show",f"{revision}:{path}"],cwd=root,stderr=subprocess.DEVNULL)
                   for revision in (original,current)]
            if [sha256(blob).hexdigest() for blob in blobs]!=[before,after]:
                return False
    except subprocess.CalledProcessError:
        return False
    return True


TERMINALS={"response.completed","response.done","response.failed","response.incomplete"}
TRANSIENT_CODES={None,"other","server_error","internal_server_error","service_unavailable","overloaded"}

def load(path):
    return json.loads(path.read_text())

def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def require(condition,message):
    if not condition:
        raise ValueError(message)

def review(job, *, ordinary_status=None):
    job=Path(job).resolve(strict=True)
    rate=ordinary_status is not None
    if rate:
        from tasks._harbor.rate_limit_recovery import exact_original, STATUS_NAME, quota_permits, valid_429, REASON
        exact_original(job)
        require(Path(ordinary_status).resolve(strict=True)==job/"private"/STATUS_NAME,
                "Expected explicit native ordinary-usage recovery status")
    stopped=load(job/"stopped.json")
    name=stopped.get("trial","")
    require(re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",name) and
            stopped.get("error")=="RuntimeError" and stopped.get("provider_status")==([429] if rate else []) and
            stopped.get("model_mismatch") is False,"Unverified stop or subscription/model rejection")
    plan=load(job/"batch-plan.json")
    requested=plan.get("requested_model","gpt-6-luna")
    require(plan.get("evaluation_protocol") in ("local-query-artifact-native-v2","local-query-artifact-native-direct-v3","local-query-artifact-native-direct-pnl-v4","local-query-artifact-native-direct-pnl-v5"),
            "Not the same native cohort")
    d=job/name; evidence=d/"artifacts/evidence"
    result=load(d/"result.json"); decision=load(evidence/"result.json"); item=decision["item"]
    require(item==int(name.split("__")[0][5:]) and decision.get("status")=="unanswered" and
            decision.get("follow") is None and decision.get("submitted_at") is None and
            result.get("verifier_result") is None and
            (result.get("exception_info") or {}).get("exception_type")=="RuntimeError",
            "A sealed or scored answer cannot be restarted")
    require(verified(load(d/"resources.json")),"Trial resource limits not verified")
    phase=result["agent_execution"]
    require(0<(_instant(phase["finished_at"])-_instant(phase["started_at"])).total_seconds()<300,
            "This is not an early upstream failure")
    path=job/"private/provider-infrastructure-review.json"
    require(not path.exists(),"Already reviewed")
    for parent in prior_jobs(job)[:-1]:
        for old in parent.glob(f"case-{item:03d}__*/artifacts/evidence/provider.jsonl"):
            require(not rows(old),"This ordinal already consumed an earlier attempt; do not retry twice")
    meter=evidence/"provider.jsonl"
    events=rows(meter)
    http=[x for x in events if x.get("event")=="http"]
    terms=[x for x in events if x.get("event") in TERMINALS]
    failed=[x for x in terms if x.get("event")=="response.failed"]
    diagnostic=d/"agent/diagnostic.txt"
    ws=(plan.get("harness")=="pi-agent-session" and not http
        and native_ws_unsealed_failure(events,requested,diagnostic.read_text()))
    if rate:
        quota_permits(load(ordinary_status),phase["finished_at"])
        valid_429(events,requested,diagnostic.read_text(),receipt={"actual_http_requests":len(http),
                  "completed_terminals":len(terms),"failed_terminals":0})
    require(rate or ws or (http and terms and len(http)==len(terms)==len({x.get("request") for x in http}) and
            [x.get("request") for x in http]==[x.get("request") for x in terms] and
            all(x.get("status")==200 for x in http) and
            exact_provider_models(terms,requested) and
            all(x.get("event") in {"response.completed","response.done","response.failed"} for x in terms) and
            len(failed)==1 and terms[-1]==failed[0] and
            failed[0].get("status")=="failed" and failed[0].get("usage")=={}),
            "No exact unsealed upstream failed terminal or native WebSocket error")
    require(all(x.get("error_code") in TRANSIENT_CODES for x in events if
                x.get("event") in {"response.failed","provider_error"}),
            "Explicit nontransient provider error requires inspection")
    require(not any(x.get("event")=="transport_error" for x in events),
            "Transport error requires separate diagnosis")
    # Do not automatically restart if a known quota is exhausted. Missing
    # percentages are not invented; actual HTTP rejection always blocks.
    for h in http:
        for percent in (h.get("quota") or {}).values():
            require(float(percent)<100,"Provider quota exhausted")
    diagnostic=d/"agent/diagnostic.txt"
    require(rate or provider_fault_diagnostic(diagnostic.read_text()),
            "Adapter did not confirm provider error")
    events_q=rows(evidence/"query-events.jsonl")
    dispatch={x["request"] for x in events_q if x["event"]=="dispatch"}
    require(dispatch=={x["request"] for x in events_q if x["event"]=="completed"} and
            not any(x["event"] in {"failed","cancelled"} for x in events_q),
            "MCP failure requires separate diagnosis")
    # A native scheduler may have started preparing a successor during stop.
    # Bind its pre-agent cancellation if present; no successor is normal on the
    # final ordinal. Never restart if another ordinal already consumed inference.
    later=[p for p in job.glob("case-*__*") if int(p.name.split("__")[0][5:])>item]
    require(len(later)<=1,"Unexpected subsequent trial directories")
    nxt=None; empty_next=False
    if later:
        nxt=later[0]
        if rate and not (nxt/"result.json").exists():
            from tasks._harbor.rate_limit_recovery import empty_successor_files
            empty_successor_files(job,nxt.name)
            empty_next=True
        else:
            next_result=load(nxt/"result.json")
            require(int(nxt.name.split("__")[0][5:])==item+1 and
                    next_result.get("agent_execution") is None and
                    (next_result.get("exception_info") or {}).get("exception_type")=="CancelledError" and
                    not (nxt/"artifacts/evidence/provider.jsonl").exists(),
                    "Successor already ran or cancellation not verified")
    files=[d/"result.json",d/"resources.json",d/"agent/exit-code.txt",diagnostic,
           evidence/"result.json",meter,evidence/"query-events.jsonl",evidence/"query-audit.jsonl",job/"stopped.json"]
    if nxt:files.extend(empty_successor_files(job,nxt.name) if empty_next else [nxt/"result.json"])
    doc={"schema":"memebench-provider-failure-review-v1","item":item,"trial":name,
         "trial_id":result["id"],"reason":REASON if rate else "upstream_native_ws_error_without_terminal" if ws else "upstream_http_200_response_failed_terminal",
         "decision":"invalid_infrastructure_diagnostic_retry_once","failed_terminal_usage":"not_reported",
         "actual_http_requests":len(http),"completed_terminals":len(terms) if ws or rate else len(terms)-1,
         "failed_terminals":0 if ws or rate else 1,**({"observed_provider_attempts":len(events)} if ws else {}),
         "meter_path":str(meter),"native_verifier":"unanswered",
         "next_trial_cancelled_before_agent":nxt.name if nxt else None,
         "reported_usage":summarize([meter]),
         "artifact_hashes":{str(f.relative_to(job)):sha256(f.read_bytes()).hexdigest() for f in files},
         "note":"Automatic bounded review: upstream failed terminal; preserve original attempt and report known/unknown usage separately. Same protocol, no valid case rerun."}
    if rate:
        doc["next_trial_pre_agent_empty"]=empty_next
        doc["ordinary_status_sha256"]=sha256(Path(ordinary_status).read_bytes()).hexdigest()
        doc["note"]="Explicit operator review after affirmative native ordinary-usage status; original HTTP429 failed terminal usage unknown, same model and ordinal once only."
    atomic_json(path,doc)
    return {"item":item,"review_sha256":sha256(path.read_bytes()).hexdigest(),"actual_http_requests":len(http)}

def _tool_transport_evidence(job, directory, trial, record):
    """The observed typed pre-dispatch MCP fanout failure, without a failed provider terminal."""
    plan=load(job/"batch-plan.json")
    requested=plan["requested_model"]
    name=directory.name;item=record["item"]
    evidence=directory/"artifacts/evidence"
    telemetry=job/"private/agent-telemetry"/f"case-{item:03d}"
    meter=evidence/"provider.jsonl"
    stopped=load(job/"stopped.json")
    require(plan["harness"]=="simple-agent" and plan["evaluation_protocol"]=="local-query-artifact-native-direct-pnl-v5"
            and re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",name) and item==int(name[5:].split("__")[0]),
            "Not the reviewed native tool-transport class")
    require(record.get("status")=="unanswered" and record.get("follow") is None and record.get("submitted_at") is None
            and record["roster_sha256"]==plan["roster_sha256"] and trial.get("verifier_result") is None
            and (trial.get("exception_info") or {}).get("exception_type")=="RuntimeError"
            and stopped=={"trial":name,"error":"RuntimeError","provider_status":[],"model_mismatch":False}
            and not (directory/"agent/inference.json").exists(),
            "A sealed, scored or non-matching native failure cannot be restarted")
    phase=trial["agent_execution"]
    elapsed=(_instant(phase["finished_at"])-_instant(phase["started_at"])).total_seconds()
    resources=load(directory/"resources.json")
    require(0<elapsed<300 and verified(resources) and all(v.get("kernel_cgroup") is not None for v in resources.values())
            and int((directory/"agent/exit-code.txt").read_text())!=0,
            "Missing early native failure or actual resource receipt")
    diagnostic=(directory/"agent/diagnostic.txt").read_text()
    tag="RuntimeError: Adapter infrastructure: "
    require(tag in diagnostic,"Missing typed adapter infrastructure diagnostic")
    detail=json.loads(diagnostic.rsplit(tag,1)[1].splitlines()[0])
    events=detail.get("diagnostics",[])
    require(detail.get("reason")=="unclassified_infrastructure" and len(events)==1
            and events[0].get("event")=="simple_oauth_error" and events[0].get("phase")=="agent_consume_output"
            and events[0].get("last_model_role")=="parent" and events[0].get("tool_failures")==[],
            "Missing matching native adapter/tool-consumption phase")
    leaves=events[0].get("leaves",[])
    require(bool(leaves) and all(x.get("category")=="connection_error" and x.get("exception_kind")=="ReadError"
                               and x.get("phase")=="agent_consume_output" and x.get("phase_source")=="last_checkpoint"
                               for x in leaves),"No actual typed MCP fanout connection ReadError")
    prompt=load(directory/"agent/task-instruction.json")
    require(all(prompt.get(k)==plan[k] for k in ("task_instruction_version","task_instruction_sha256")),
            "Task instruction receipt differs")
    session=rows(telemetry/"session.jsonl")
    instructions=[x for x in session if x.get("event")=="task_instruction"]
    calls=[x for x in session if x.get("event")=="tool_call"]
    require(len(instructions)==1 and instructions[0].get("sha256")==plan["task_instruction_sha256"]
            and instructions[0].get("version")==plan["task_instruction_version"]
            and instructions[0].get("harness")==plan["harness"] and instructions[0].get("model")==requested
            and instructions[0].get("effort")==plan["reasoning_effort"]
            and bool(calls) and len({x.get("id") for x in calls})==len(calls)
            and all(x.get("id") and x.get("agent")=="parent" and x.get("namespace")=="memebench" for x in calls)
            and not any(x.get("event")=="tool_result" for x in session)
            and session[-1].get("event")=="harness_end" and session[-1].get("status")=="failed",
            "Missing matching native tool fanout without tool results")
    require(not rows(evidence/"query-events.jsonl") and not rows(evidence/"query-audit.jsonl")
            and not rows(telemetry/"native-tools.jsonl")
            and (telemetry/"provider.jsonl").read_bytes()==meter.read_bytes(),
            "Tool dispatch, local execution, or provider telemetry differs")
    provider=rows(meter)
    http=[x for x in provider if x.get("event")=="http"]
    terminals=[x for x in provider if x.get("event") in ("response.completed","response.done")]
    usage=summarize([meter])
    require(bool(http) and len(provider)==len(http)+len(terminals)==2*len(http)
            and len(http)==len(terminals)==len({x.get("request") for x in http})
            and [x.get("request") for x in http]==[x.get("request") for x in terminals]
            and all(x.get("request") and x.get("status")==200 for x in http)
            and all(x.get("status")=="completed" and x.get("usage_reported") is True
                    and type(x.get("usage",{}).get("input_tokens")) is int
                    and type(x.get("usage",{}).get("output_tokens")) is int for x in terminals)
            and exact_provider_models(terminals,requested)
            and usage["http_requests"]==usage["terminal_responses"]==len(http)
            and usage["missing_terminal_responses"]==0,
            "Original native provider completion/usage was not fully observed")
    active={"item":item,"trial":name}
    require(load(job/"private/mcp-evidence/active.json")==active
            and load(job/"private/mcp-evidence/activate.json")==active,
            "MCP case moved beyond the unresolved ordinal")
    later=[p for p in job.glob("case-*__*") if int(p.name.split("__")[0][5:])>item]
    require(len(later)<=1,"Unexpected subsequent trial directories")
    nxt=None
    files=[job/"batch-plan.json",directory/"result.json",directory/"resources.json",
           directory/"agent/diagnostic.txt",directory/"agent/exit-code.txt",directory/"agent/task-instruction.json",
           evidence/"result.json",meter,evidence/"query-events.jsonl",evidence/"query-audit.jsonl",
           telemetry/"session.jsonl",telemetry/"provider.jsonl",telemetry/"native-tools.jsonl",
           job/"stopped.json",job/"private/mcp-evidence/active.json",job/"private/mcp-evidence/activate.json"]
    if later:
        nxt=later[0];r=load(nxt/"result.json");next_telemetry=job/"private/agent-telemetry"/f"case-{item+1:03d}"
        require(int(nxt.name.split("__")[0][5:])==item+1 and r.get("agent_execution") is None
                and (r.get("exception_info") or {}).get("exception_type")=="CancelledError"
                and not (nxt/"artifacts/evidence/provider.jsonl").exists()
                and not (nxt/"artifacts/evidence/result.json").exists(),
                "Successor already ran or pre-Agent cancellation not verified")
        files.append(nxt/"result.json")
        for n in ("session.jsonl","native-tools.jsonl","provider.jsonl"):
            q=next_telemetry/n
            if q.exists():
                require(q.stat().st_size==0,"Cancelled successor contains native execution telemetry")
                files.append(q)
    for parent in prior_jobs(job)[:-1]:
        for old in parent.glob(f"case-{item:03d}__*/artifacts/evidence/provider.jsonl"):
            require(not rows(old),"This ordinal already consumed an earlier attempt; do not retry twice")
    return {"item":item,"trial":name,"trial_id":trial["id"],"reason":REVIEWED_TOOL_TRANSPORT_REASON,
            "decision":"invalid_infrastructure_diagnostic_retry_once","actual_provider_requests":len(http),
            "next_trial_cancelled_before_agent":nxt.name if nxt else None,
            "reported_usage":usage,"artifact_hashes":{str(f.relative_to(job)):sha256(f.read_bytes()).hexdigest() for f in files}},elapsed,meter


def reviewed_tool_transport_failure(job,directory,trial,record,review,path):
    expected,elapsed,meter=_tool_transport_evidence(job,directory,trial,record)
    require(review==expected,"Reviewed native tool-transport source evidence changed")
    return {"item":record["item"],"job":job.name,"trial":directory.name,"trial_id":trial["id"],
            "reason":REVIEWED_TOOL_TRANSPORT_REASON,"review_sha256":sha256(path.read_bytes()).hexdigest(),
            "actual_provider_requests":expected["actual_provider_requests"],"previous_agent_seconds":elapsed,
            "meter_path":str(meter)}


def review_tool_transport(job):
    """Explicitly admit only a hash-bound, unsealed tool-transport fault for one retry."""
    job=Path(job).resolve(strict=True)
    path=job/"private/reviewed-infrastructure.json"
    require(not path.exists(),"Already reviewed")
    name=load(job/"stopped.json").get("trial","")
    require(re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",name),"Missing actual stopped trial")
    directory=job/name
    result=load(directory/"result.json")
    record=load(directory/"artifacts/evidence/result.json")
    reviewed,_,_=_tool_transport_evidence(job,directory,result,record)
    atomic_json(path,{"schema":"memebench-reviewed-infrastructure-v1","reviewed":[reviewed]})
    return {"item":reviewed["item"],"review_sha256":sha256(path.read_bytes()).hexdigest(),
            "actual_provider_requests":reviewed["actual_provider_requests"]}


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--ordinary-status",type=Path,help="Explicit exact historical HTTP429 recovery; affirmative native account receipt required")
    mode.add_argument("--tool-transport",action="store_true",help="Explicit reviewed native MCP fanout ReadError; original provider usage retained")
    a=p.parse_args()
    print(json.dumps(review_tool_transport(a.job) if a.tool_transport else review(a.job,ordinary_status=a.ordinary_status),sort_keys=True))
