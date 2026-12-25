"""Host-only bounded recovery of a proven upstream failed terminal.

No native harness retry is altered. Re-run only an unresolved case, once,
after native Harbor and its MCP sidecar have fully stopped.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from tasks._harbor.meter import summarize
from tasks._harbor.resources import verified
from tasks.copy_trading_zeroshot.harbor_batch import prior_jobs, atomic_json, _instant, provider_fault_diagnostic, exact_provider_models, native_ws_unsealed_failure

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

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path)
    p.add_argument("--ordinary-status",type=Path,help="Explicit exact historical HTTP429 recovery; affirmative native account receipt required")
    a=p.parse_args()
    print(json.dumps(review(a.job,ordinary_status=a.ordinary_status),sort_keys=True))
