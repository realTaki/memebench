"""Host-only bounded recovery of a proven upstream failed terminal.

No native harness retry is altered. Re-run only an unresolved case, once,
after native Harbor and its MCP sidecar have fully stopped.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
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


# New source-addressed cohorts can retain their unchanged participant and
# evaluator after a narrowly reviewed host-only tool transport failure.
_TOOL_TRANSPORT_HOST_PATHS = {
    "tasks/_harbor/provider_recovery.py",
    "tasks/_harbor/run.py",
    "tasks/tests/test_harbor_provider_recovery.py",
}

def selected_resume_projection(explicit, prior, allowed):
    """Omitted resume projection means the sealed prior arm, not a new full arm."""
    if prior is None:
        selected=explicit if explicit is not None else "full"
    else:
        selected=prior.get("evidence_projection")
        require(explicit is None or explicit==selected,"Cannot resume with a different evidence projection")
    require(selected in allowed,"Missing or unsupported sealed evidence projection")
    return selected


def reviewed_same_source_transport(root, original, current, mcp_source, canonical, *, continued=False):
    """Exact descendant host-only fix, with raw evaluator equality (no migration)."""
    from tasks.copy_trading_zeroshot.evaluation_identity import evaluator_identity
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=root)
    try:
        changes=set(git("diff","--name-only",original,current).decode().splitlines())
        # The follow-up receipt-only refinement leaves the previously reviewed
        # runner byte-identical, rather than requiring a gratuitous runner edit.
        receipt_paths = _TOOL_TRANSPORT_HOST_PATHS - {"tasks/_harbor/run.py"}
        allowed = (_TOOL_TRANSPORT_HOST_PATHS | {"tasks/_harbor/run_shared.sh"},) if continued else (_TOOL_TRANSPORT_HOST_PATHS, receipt_paths)
        if changes not in allowed:
            return False
        if changes == receipt_paths and not (
            git("show",f"{original}:tasks/_harbor/run.py") ==
            git("show",f"{current}:tasks/_harbor/run.py") ==
            git("show",f"{canonical}:tasks/_harbor/run.py")
        ):
            return False
        git("merge-base","--is-ancestor",original,current)
        if any(git("show",f"{current}:{p}") != git("show",f"{canonical}:{p}") for p in changes):
            return False
        maps=[evaluator_identity(root=root,commit=c) for c in (original,current,mcp_source)]
        return maps[0]==maps[1]==maps[2] and all(
            git("show",f"{original}:{p}")==git("show",f"{current}:{p}")==git("show",f"{mcp_source}:{p}")
            for p in maps[0])
    except subprocess.CalledProcessError:
        return False

def _readonly_undelivered_fanout(session, query_events, provider, *, child_finished=None, query_audit=(), replayed_audits=()):
    """Only a final undelivered read-only batch, not a partially executed submit.

    Earlier read-only calls must have exactly one matching completed evaluator
    dispatch and successful result. The final batch has no native result.
    A read-only pending call may have reached a fully completed evaluator
    dispatch, but only if its exact call, arguments and times prove it was
    completed before the failed harness without a returned result. The outer
    review still forbids scoring, local execution or query-file creation.
    """
    from tasks.copy_trading_zeroshot.mcp.schema import _TOOL_DESCRIPTIONS
    allowed=set(_TOOL_DESCRIPTIONS)
    calls={}; results={}; events=[x for x in session if x.get("event") in ("tool_call","tool_result")]
    require(all(x.get("seq")==i for i,x in enumerate(session,1))
            and all(_instant(x["at"])<=_instant(y["at"]) for x,y in zip(session,session[1:]))
            and bool(events) and all(x.get("name") in allowed and x.get("agent")=="parent" for x in events),
            "Unexpected or write-capable tool in reviewed read-only fanout")
    for x in events:
        ident=x.get("id")
        require(isinstance(ident,str) and bool(ident),"Missing native tool ID")
        if x["event"]=="tool_call":
            arg=json.loads(x["args"])
            require(ident not in calls and isinstance(arg,dict) and x.get("namespace")=="memebench","Duplicate or invalid native call")
            calls[ident]=x
        else:
            result=x.get("result")
            require(ident in calls and ident not in results and calls[ident]["name"]==x["name"]
                    and isinstance(result,dict) and isinstance(result.get("content"),list)
                    and not result.get("isError") and _instant(calls[ident]["at"])<=_instant(x["at"]),
                    "Missing matching successful read-only result")
            results[ident]=x
    pending=[x for k,x in calls.items() if k not in results]
    require(bool(pending) and len(events)>=len(pending)
            and events[-len(pending):]==pending
            and all(x.get("event")=="tool_call" for x in pending),
            "Final native read-only batch not wholly undelivered")
    terminals=[x for x in provider if x.get("event") in ("response.completed","response.done")]
    require(bool(terminals) and all(_instant(x["at"])>=_instant(terminals[-1]["observed_at"]) for x in pending)
            and all(_instant(x["at"])<_instant(terminals[-1]["observed_at"]) for x in results.values())
            and _instant(session[-1]["at"])>=max(_instant(x["at"]) for x in pending),
            "Earlier results or final pending batch do not match last completed native turn")
    matches=defaultdict(list)
    for x in query_events:
        require(x.get("tool") in allowed and isinstance(x.get("request"),str)
                and x.get("event") in ("dispatch","begin_execute","completed"),"Unknown, failed or write-capable evaluator dispatch")
        matches[x["request"]].append(x)
    def key(name,args):
        return name,json.dumps(args,sort_keys=True,separators=(",",":"))
    completed=Counter()
    earlier_groups=[]
    late_calls=set()
    after_failure=set()
    empty_audits=Counter()
    replay_audits=Counter()
    first_pending=min(_instant(x["at"]) for x in pending)
    failed_at=_instant(session[-1]["at"])
    cutoff=failed_at if child_finished is None else _instant(child_finished)
    require(failed_at<=cutoff and (child_finished is not None or not query_audit)
            and (not replayed_audits or list(replayed_audits)==list(query_audit)),
            "Unexpected post-failure tool output or child completion")
    # The only newly admitted audit is an exact zero-row replies query. It
    # produces no artifact or market data; a nonempty/file-backed result is
    # never a continuation receipt for this fault class.
    for a in query_audit:
        if replayed_audits:
            require(set(a)=={"tool","arguments","rows","count","bytes","sha256","next_offset"}
                    and a["tool"] in ("token_replies","token_history") and isinstance(a["arguments"],dict)
                    and all(type(a[k]) is int and a[k]>0 for k in ("rows","count","bytes"))
                    and a["rows"]<=a["count"] and re.fullmatch(r"[a-f0-9]{64}",a["sha256"]) is not None
                    and a["sha256"]!=sha256(b"").hexdigest(),
                    "Unexpected or non-reproducible nonempty query audit")
            replay_audits[key(a["tool"],a["arguments"])]+=1
            continue
        require(set(a)=={"tool","arguments","rows","count","bytes","sha256","next_offset"}
                and a["tool"]=="token_replies" and isinstance(a["arguments"],dict)
                and all(type(a[k]) is int and a[k]==0 for k in ("rows","count","bytes"))
                and a["sha256"]==sha256(b"").hexdigest() and a["next_offset"] is None,
                "Nonempty or unexpected query audit in abandoned read-only batch")
        empty_audits[key(a["tool"],a["arguments"])]+=1
    for events in matches.values():
        require([x["event"] for x in events]==["dispatch","begin_execute","completed"]
                and len({x["tool"] for x in events})==1
                and len({x.get("role") for x in events})==1
                and isinstance(events[0].get("arguments"),dict)
                and _instant(events[0]["at"])<=_instant(events[1]["at"])<=_instant(events[2]["at"]),
                "Incomplete, failed or unmatched read-only evaluator dispatch")
        k=key(events[0]["tool"],events[0]["arguments"])
        if _instant(events[2]["at"]) < first_pending:
            earlier_groups.append(events)
            completed[k]+=1
            continue
        # A completed read-only dispatch after this batch began is admissible
        # only as a unique matching pending call. Its output never reached the
        # model. A separately verified continuation may also drain a previously
        # issued read-only request during child shutdown (not after child exit).
        candidates=[x for x in pending
                    if key(x["name"],json.loads(x["args"]))==k
                    and _instant(x["at"])<=min(_instant(events[0]["at"]),failed_at)
                    and _instant(events[2]["at"])<=cutoff]
        require(len(candidates)==1 and candidates[0]["id"] not in late_calls
                and events[2].get("phase") in ("serialize","output_policy")
                and isinstance(events[0].get("role"),str) and bool(events[0]["role"]),
                "Unmatched, duplicate or late-after-failure read-only dispatch")
        late_calls.add(candidates[0]["id"])
        if _instant(events[2]["at"])>failed_at:
            after_failure.add(candidates[0]["id"])
        if empty_audits[k]:
            require(empty_audits[k]==1 and events[2]["phase"]=="serialize",
                    "Duplicate or non-serialized zero-row audit")
            empty_audits[k]-=1
        if replay_audits[k]:
            require(replay_audits[k]==1 and events[0]["role"]=="coin" and events[2]["phase"]=="serialize",
                    "Ambiguous, wrong-role or non-serialized replayed audit")
            replay_audits[k]-=1
    expected=Counter(key(calls[i]["name"],json.loads(calls[i]["args"])) for i in results)
    require(completed==expected,"Earlier read-only native results and evaluator dispatches differ")
    # A later request cannot accidentally be counted as an earlier one: bind
    # exact result IDs and require each prior dispatch to precede its result.
    outstanding=defaultdict(list)
    for i,x in results.items():outstanding[key(x["name"],json.loads(calls[i]["args"]))].append((calls[i],x))
    for events in earlier_groups:
        k=key(events[0]["tool"],events[0]["arguments"])
        candidates=[(c,r) for c,r in outstanding[k]
                    if _instant(c["at"])<=_instant(events[0]["at"])<=_instant(events[2]["at"])<=_instant(r["at"])]
        require(len(candidates)==1,"Ambiguous or unmatched read-only result timing")
        outstanding[k].remove(candidates[0])
    require(all(not x for x in outstanding.values()),"Unmatched read-only result")
    require(not any(empty_audits.values()) and not any(replay_audits.values()),"Unmatched read-only query audit")
    receipt={"completed_readonly_calls":len(results),"undelivered_readonly_calls":len(pending)}
    # Preserve the exact old fully undispatched review receipt format.
    if late_calls:receipt["completed_but_undelivered_readonly_calls"]=len(late_calls)
    if after_failure:receipt["completed_during_child_shutdown_readonly_calls"]=len(after_failure)
    if replayed_audits:receipt["verified_replayed_query_audits"]=len(replayed_audits)
    elif query_audit:receipt["verified_zero_row_query_audits"]=len(query_audit)
    return receipt


def exact_agent_archive_transition(root, original, current, original_paths, current_paths, expected_changes):
    """Prove every archived participant input, including its Dockerfile.

    The caller supplies the exact reviewed raw digest pairs, not a path
    whitelist. A missing, added or differently changed input is inadmissible.
    """
    original_set, current_set = set(original_paths), set(current_paths)
    require(original_set == current_set and set(expected_changes) <= original_set,
            "Reviewed participant archive input set differs")
    actual = {}
    for path in sorted(original_set):
        before, after = (sha256(subprocess.check_output(
            ["git", "show", f"{revision}:{path}"], cwd=root)).hexdigest()
            for revision in (original, current))
        if before != after:
            actual[path] = (before, after)
    require(actual == expected_changes, "Reviewed participant archive blob transition differs")
    return {path: {"original_sha256": pair[0], "agent_source_sha256": pair[1]}
            for path, pair in actual.items()}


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

def previous_transport_recovery(job, plan):
    """Verify the consumed, distinct first recovery before a second review.

    The earlier review is still enforced against its original artifacts;
    the dispatch marker binds the resumed job's exact plan, participant and
    original physical evaluator. Never allow a third recovery or same ordinal.
    """
    chain=prior_jobs(job)
    require(len(chain)==2,"Expected exactly one earlier reviewed transport recovery")
    parent=chain[0]
    parent_plan=load(parent/"batch-plan.json")
    review_path=parent/"private/reviewed-infrastructure.json"
    marker_path=parent/"private/tool-transport-recovery-dispatched.json"
    review=load(review_path)
    require(review.get("schema")=="memebench-reviewed-infrastructure-v1"
            and len(review.get("reviewed",[]))==1,"Missing unique original transport review")
    first=review["reviewed"][0]
    require(first.get("reason")==REVIEWED_TOOL_TRANSPORT_REASON and
            re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",first.get("trial","")) is not None,
            "Wrong original reviewed transport fault")
    directory=parent/first["trial"]
    evidence=directory/"artifacts/evidence"
    invalid=reviewed_tool_transport_failure(parent,directory,load(directory/"result.json"),
                                            load(evidence/"result.json"),first,review_path)
    marker=load(marker_path)
    resume=load(job/"private/resume.json")
    require(marker=={"job":str(job.resolve(strict=True)),
                     "agent_source_commit":plan["agent_source_commit"],
                     "agent_image_id":plan["agent_image_id"],
                     "plan_sha256":sha256((job/"batch-plan.json").read_bytes()).hexdigest(),
                     "review_sha256":invalid["review_sha256"]}
            and resume.get("prior_jobs")==[str(parent)]
            and resume.get("invalidated_infrastructure_attempts")==[invalid]
            and resume.get("retained")==list(range(1,first["item"]))
            and resume.get("missing")==list(range(first["item"],plan["size"]+1))
            and len(resume.get("execution_lineage",[]))==len(resume["retained"])
            and plan.get("transport_recovery_original_job")==parent.name
            and plan.get("transport_recovery_review_sha256")==invalid["review_sha256"]
            and plan.get("agent_source_commit")==parent_plan.get("agent_source_commit")==parent_plan.get("commit")
            and plan.get("commit")!=plan.get("agent_source_commit")
            and all(plan.get(k)==parent_plan.get(k) for k in (
                "agent_image_id","agent_image_ref","agent_source_sha256","mcp_source_commit","configuration",
                "requested_model","reasoning_effort","seed","size","queue_sha256","roster_sha256",
                "server_roster_admission_sha256","evidence_projection","evidence_projection_sha256",
                "task_instruction_version","task_instruction_sha256","evaluation_protocol"))
            and plan.get("mcp_source_commit")==plan.get("transport_recovery_mcp_source"),
            "Original reviewed recovery marker, source, admission or lineage differs")
    resources=load(directory/"resources.json")
    require(plan.get("transport_recovery_mcp_image_id")==resources["mcp-server"]["image_id"]
            and plan.get("transport_recovery_mcp_container_id")==resources["mcp-server"]["container_id"],
            "Original reviewed evaluator differs")
    return {"item":first["item"],"job":parent.name,"review_sha256":invalid["review_sha256"],
            "dispatch_sha256":sha256(marker_path.read_bytes()).hexdigest(),
            "prior_resume_sha256":sha256((job/"private/resume.json").read_bytes()).hexdigest()}


READONLY_PAGE_REPLAY="reviewed-readonly-page-replay.json"
READONLY_REPLAY_EXECUTOR="reviewed-readonly-page-executor.json"

def _replay_runtime():
    from importlib.metadata import distributions
    import platform
    root=Path(__file__).resolve().parents[2]
    requirements=root/"tasks/copy_trading_zeroshot/agent/requirements-mcp.txt"
    dockerfile=root/"tasks/_harbor/Dockerfile"
    pins={"mcp":re.search(r"(?m)^mcp==([^\s]+)$",requirements.read_text()).group(1),
          "pyarrow":re.search(r"\bpyarrow==([^\s]+)",dockerfile.read_text()).group(1)}
    versions={}
    for dist in distributions():
        name=re.sub(r"[-_.]+","-",dist.metadata["Name"]).lower()
        require(name not in versions or versions[name]==dist.version,"Ambiguous replay dependency inventory")
        versions[name]=dist.version
    return {"python":platform.python_version(),"implementation":platform.python_implementation(),
            "architecture":platform.machine(),"pins":pins,"packages":versions,
            "requirements_mcp_sha256":sha256(requirements.read_bytes()).hexdigest(),
            "mcp_dockerfile_sha256":sha256(dockerfile.read_bytes()).hexdigest()}


def _runtime_compatible(runtime):
    return all(runtime["packages"].get(k)==v for k,v in runtime["pins"].items())


def _reproduce_pages_direct(job, shared, examples):
    """Independently reproduce the original read-only page audit, not its
    model response. Only deterministic non-image replies/history pages are
    admitted, from the exact originally issued V1 case and projection.
    """
    from tempfile import TemporaryDirectory
    from tasks.copy_trading_zeroshot import CopyTrading
    from tasks.copy_trading_zeroshot.harbor_batch import load_case
    from tasks.copy_trading_zeroshot.release import verify_files
    from tasks.copy_trading_zeroshot.evaluation_identity import evaluator_identity
    from tasks.copy_trading_zeroshot.mcp.server import _check_output, FILE_TOOLS, InputValidator, INPUT_FORMATS
    from tasks.copy_trading_zeroshot.agent.contract import bind_role_tools
    from tasks.copy_trading_zeroshot.mcp.evidence_projection import mask_page, projection_sha256
    from tasks.copy_trading_zeroshot.mcp.query_artifacts import materialize
    require(_runtime_compatible(_replay_runtime()),"Exact pinned MCP/PyArrow replay interpreter required")
    job=Path(job).resolve(strict=True);shared=Path(shared).resolve(strict=True);examples=Path(examples).resolve(strict=True)
    plan=load(job/"batch-plan.json");name=load(job/"stopped.json")["trial"]
    require(re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",name) is not None
            and len(prior_jobs(job))==1 and plan.get("agent_source_commit")==plan.get("commit")
            and plan.get("roster_origin")=="mcp-server" and plan.get("agent_image_ref")
            and plan.get("evidence_projection_sha256")==projection_sha256(),
            "Only an initial source-addressed independent case with its exact projection may replay these pages")
    directory=job/name;evidence=directory/"artifacts/evidence"
    record=load(evidence/"result.json");trial=load(directory/"result.json");item=record["item"]
    require(record.get("status")=="unanswered" and record.get("follow") is None
            and record.get("submitted_at") is None and trial.get("verifier_result") is None
            and not (directory/"agent/inference.json").exists(),
            "A submitted or scored case cannot be a page-replay recovery")
    telemetry=job/"private/agent-telemetry"/f"case-{item:03d}"
    audit=rows(evidence/"query-audit.jsonl")
    require(bool(audit),"No original read-only page audit to reproduce")
    _readonly_undelivered_fanout(rows(telemetry/"session.jsonl"),rows(evidence/"query-events.jsonl"),
        rows(evidence/"provider.jsonl"),child_finished=trial["agent_execution"]["finished_at"],
        query_audit=audit,replayed_audits=audit)
    root=Path(__file__).resolve().parents[2];source=plan["commit"]
    identity=evaluator_identity(root=root,commit=source)
    require(identity==evaluator_identity(root=root,commit="HEAD")
            and all((root/p).read_bytes()==subprocess.check_output(["git","show",f"{source}:{p}"],cwd=root)
                    for p in identity),"Live read-only evaluator is not the originally pinned raw source")
    require(verify_files(shared,examples)==1,"Exact original V1 task release required")
    task=CopyTrading.from_dataset(shared,task_dataset=examples)
    sample,roster=load_case(task,job/"private/roster.json",plan["roster_sha256"],item)
    require(sample["sample_id"]==record["sample_id"] and record["release"]==roster["release"],
            "Replayed page's issued sample or release differs")
    tools=bind_role_tools("coin",task.run_with_tool(lambda **kw:kw["tools"],sample,role="coin"),allow_reply_text=True)
    specs={s["name"]:s for s in tools.tool_schemas}
    with TemporaryDirectory(prefix="memebench-readonly-page-replay-") as td:
        out=Path(td);audit_path=out/"audit.jsonl"
        for original in audit:
            name=original["tool"];args=original["arguments"]
            require(name in FILE_TOOLS and name in specs and not list(
                InputValidator(specs[name]["input_schema"],format_checker=INPUT_FORMATS).iter_errors(args)),
                "Replayed read-only page does not match original role schema")
            page=tools(name,**args);_check_output(page)
            page=mask_page(plan["evidence_projection"],name,page,allow_reply_text=True)
            output=materialize(out,audit_path,name,args,page)
            generated=rows(audit_path)[-1];data=(out/Path(output["path"]).name).read_bytes()
            require(generated==original and len(data)==original["bytes"] and sha256(data).hexdigest()==original["sha256"],
                    "Independent read-only page replay differs from the original audited bytes")
        require(rows(audit_path)==audit,"Replayed page audit order differs")
    return {"schema":"memebench-offline-query-audit-replay-v1","source":source,
            "evaluator_identity_sha256":sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
            "shared":str(shared),"examples":str(examples),"dataset":roster["dataset"],
            "item":item,"trial_id":trial["id"],"sample_id":sample["sample_id"],"role":"coin",
            "first_buy_timestamp":str(sample["first_buy_timestamp"]),"first_buy_block_id":sample["first_buy_block_id"],
            "projection":plan["evidence_projection"],"projection_sha256":plan["evidence_projection_sha256"],
            "roster_sha256":plan["roster_sha256"],"original_query_audit_sha256":sha256((evidence/"query-audit.jsonl").read_bytes()).hexdigest(),
            "original_query_events_sha256":sha256((evidence/"query-events.jsonl").read_bytes()).hexdigest(),
            "original_session_sha256":sha256((telemetry/"session.jsonl").read_bytes()).hexdigest(),"queries":audit}


def _page_replay_result(job, shared, examples):
    """The Harbor host venv may have a different MCP SDK. Reexecute the
    tracked verifier under the operator's exact compatible interpreter,
    without importing or changing its evaluator packages in Harbor.
    """
    root=Path(__file__).resolve().parents[2]
    runtime=_replay_runtime()
    configured=os.environ.get("MEME_READONLY_REPLAY_PYTHON","")
    if not configured and _runtime_compatible(runtime):
        return {"proof":_reproduce_pages_direct(job,shared,examples),"runtime":runtime}
    executable=Path(configured)
    require(bool(configured) and executable.is_absolute() and executable.is_file()
            and os.access(executable,os.X_OK) and not (executable.stat().st_mode & 0o022),
            "Set MEME_READONLY_REPLAY_PYTHON to an executable in the pinned MCP/PyArrow evaluator environment")
    raw=subprocess.check_output([str(executable),"-I","-c",
        "import json,sys;sys.path.insert(0,sys.argv[1]);from tasks._harbor.provider_recovery import _replay_runtime,_reproduce_pages_direct;"
        "print(json.dumps({'proof':_reproduce_pages_direct(*sys.argv[2:]),'runtime':_replay_runtime()},sort_keys=True))",
        str(root),str(job),str(shared),str(examples)],cwd=root,timeout=180,text=True)
    result=json.loads(raw)
    require(set(result)=={"proof","runtime"} and _runtime_compatible(result["runtime"])
            and all(result["runtime"][k]==runtime[k] for k in ("pins","requirements_mcp_sha256","mcp_dockerfile_sha256")),
            "Configured replay interpreter differs from pinned evaluator requirements")
    return result


def _replay_executor_doc(job, result):
    job=Path(job).resolve(strict=True)
    replay_path=job/"private"/READONLY_PAGE_REPLAY
    review_path=job/"private/reviewed-infrastructure.json"
    review=load(review_path)["reviewed"]
    digest=sha256(replay_path.read_bytes()).hexdigest()
    require(len(review)==1 and review[0].get("verified_readonly_page_replay",{}).get("sha256")==digest
            and result["proof"]==load(replay_path) and _runtime_compatible(result["runtime"]),
            "Exact private page replay and infrastructure review differ from the reproducible executor result")
    return {"schema":"memebench-readonly-page-replay-executor-v1",
            "review_sha256":sha256(review_path.read_bytes()).hexdigest(),"replay_sha256":digest,
            "runtime":result["runtime"],"runtime_sha256":sha256(
                json.dumps(result["runtime"],sort_keys=True,separators=(",",":")).encode()).hexdigest()}


def bind_replay_executor(job):
    """One explicit execution provenance receipt; never change the original
    review or replay proof. Every later qualifying replay must match it.
    """
    job=Path(job).resolve(strict=True);path=job/"private"/READONLY_REPLAY_EXECUTOR
    require(not path.exists(),"Replay executor already bound")
    proof=load(job/"private"/READONLY_PAGE_REPLAY)
    result=_page_replay_result(job,proof["shared"],proof["examples"])
    doc=_replay_executor_doc(job,result);atomic_json(path,doc)
    return {"sha256":sha256(path.read_bytes()).hexdigest(),"runtime_sha256":doc["runtime_sha256"]}


def reproduce_undelivered_pages(job, shared, examples):
    result=_page_replay_result(job,shared,examples)
    path=Path(job)/"private"/READONLY_REPLAY_EXECUTOR
    if path.is_file():
        require(load(path)==_replay_executor_doc(job,result),"Pinned independent replay executor or exact page proof changed")
    return result["proof"]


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
    source_addressed=bool(plan.get("agent_image_ref"))
    continued=None
    replayed=None
    if source_addressed:
        fingerprint=plan.get("agent_source_sha256","")
        if plan.get("agent_source_commit")!=plan.get("commit"):
            continued=previous_transport_recovery(job,plan)
            require(continued["item"]<item
                    and plan["transport_recovery_mcp_image_id"]==resources["mcp-server"]["image_id"]
                    and plan["transport_recovery_mcp_container_id"]==resources["mcp-server"]["container_id"],
                    "The new fault is not a distinct case on its original verified evaluator")
        require(re.fullmatch(r"[a-f0-9]{64}",fingerprint) is not None
                and plan["agent_image_ref"]=="memebench-agent:simple-"+fingerprint
                and plan.get("agent_image_id")==resources["main"].get("image_id")
                and re.fullmatch(r"sha256:[a-f0-9]{64}",plan.get("agent_image_id","")) is not None
                and (plan.get("agent_source_commit")==plan.get("commit") or continued is not None) and plan.get("roster_origin")=="mcp-server"
                and re.fullmatch(r"[a-f0-9]{64}",plan.get("server_roster_admission_sha256","")) is not None
                and sha256((job/"private/mcp-evidence/roster-admission.json").read_bytes()).hexdigest()==plan["server_roster_admission_sha256"]
                and sha256((job/"private/roster.json").read_bytes()).hexdigest()==plan["roster_sha256"]
                and record.get("server_roster_admission_sha256")==plan.get("server_roster_admission_sha256")
                and record.get("evidence_projection")==plan.get("evidence_projection")
                and record.get("evidence_projection_sha256")==plan.get("evidence_projection_sha256"),
                "Missing exact source-addressed participant, projection or server admission")
    session=rows(telemetry/"session.jsonl")
    instructions=[x for x in session if x.get("event")=="task_instruction"]
    calls=[x for x in session if x.get("event")=="tool_call"]
    require(len(instructions)==1 and instructions[0].get("sha256")==plan["task_instruction_sha256"]
            and instructions[0].get("version")==plan["task_instruction_version"]
            and instructions[0].get("harness")==plan["harness"] and instructions[0].get("model")==requested
            and instructions[0].get("effort")==plan["reasoning_effort"]
            and bool(calls) and len({x.get("id") for x in calls})==len(calls)
            and all(x.get("id") and x.get("agent")=="parent" and x.get("namespace")=="memebench" for x in calls)
            and (source_addressed or not any(x.get("event")=="tool_result" for x in session))
            and session[-1].get("event")=="harness_end" and session[-1].get("status")=="failed",
            "Missing matching native tool fanout without tool results")
    audit=rows(evidence/"query-audit.jsonl")
    replay_path=job/"private"/READONLY_PAGE_REPLAY
    if replay_path.is_file():
        require(source_addressed and continued is None and bool(audit),"Unexpected read-only page replay receipt")
        prior_replay=load(replay_path)
        require(prior_replay==reproduce_undelivered_pages(job,prior_replay["shared"],prior_replay["examples"]),
                "Exact independent read-only page replay receipt differs")
        replayed={"sha256":sha256(replay_path.read_bytes()).hexdigest(),"queries":len(audit)}
    require((source_addressed or not rows(evidence/"query-events.jsonl")) and (continued is not None or replayed is not None or not audit)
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
    fanout=_readonly_undelivered_fanout(session,rows(evidence/"query-events.jsonl"),provider,
        **({"child_finished":phase["finished_at"],"query_audit":audit,
           "replayed_audits":audit if replayed else ()} if continued or replayed else {})) if source_addressed else {}
    if source_addressed:
        require((job/"private/mcp-evidence/result.json").read_bytes()==(evidence/"result.json").read_bytes(),
                "Original current MCP result differs")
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
    if source_addressed:
        files.extend((job/"private/mcp-evidence/result.json",job/"private/mcp-evidence/roster-admission.json",job/"private/roster.json"))
    if continued or replayed:
        decision=job/"private/mcp-evidence/decision.json"
        sealed=load(decision)
        require(sealed.get("status")=="unanswered" and sealed.get("follow") is None
                and sealed.get("submitted_at") is None
                and all(sealed.get(k)==record.get(k) for k in ("item","sample_id","release","roster_sha256",
                    "server_roster_admission_sha256","evidence_projection","evidence_projection_sha256"))
                and not any(p.is_file() for p in (job/"private/query-files").rglob("*"))
                and not any(p.is_file() for p in (telemetry/"session-files").rglob("*")),
                "Abandoned case contains a decision, query file or local artifact")
        files.append(decision)
        if continued:files.append(job/"private/resume.json")
        if replayed:files.append(replay_path)
    if later:
        nxt=later[0];r=load(nxt/"result.json");next_telemetry=job/"private/agent-telemetry"/f"case-{item+1:03d}"
        empty_pre_agent=(source_addressed and r.get("exception_info") is None
            and all(r.get(k) is None for k in ("agent_setup","agent_result","verifier_result","verifier","step_results"))
            and isinstance(r.get("environment_setup"),dict)
            and _instant(r["started_at"])<=_instant(r["environment_setup"]["started_at"])
            <=_instant(r["environment_setup"]["finished_at"])<=_instant(r["finished_at"])
            and {str(p.relative_to(nxt)) for p in nxt.rglob("*") if p.is_file()}=={"result.json","config.json","trial.log"}
            and (nxt/"trial.log").stat().st_size==0)
        successor_provider=nxt/"artifacts/evidence/provider.jsonl"
        successor_tools=nxt/"artifacts/agent/native-tools.jsonl"
        allowed_cancelled_files={"result.json","config.json","trial.log","exception.txt","artifacts/manifest.json",
                                 "artifacts/evidence/provider.jsonl","artifacts/agent/native-tools.jsonl"}
        empty_cancelled=((continued is not None or replayed is not None) and (r.get("exception_info") or {}).get("exception_type")=="CancelledError"
                         and all(r.get(k) is None for k in ("agent_setup","agent_result","verifier_result","verifier","step_results"))
                         and all(not p.exists() or p.stat().st_size==0 for p in (successor_provider,successor_tools))
                         and {str(p.relative_to(nxt)) for p in nxt.rglob("*") if p.is_file()}<=allowed_cancelled_files)
        require(int(nxt.name.split("__")[0][5:])==item+1 and r.get("agent_execution") is None
                and ((r.get("exception_info") or {}).get("exception_type")=="CancelledError" or empty_pre_agent)
                and (continued is None and replayed is None or empty_cancelled or empty_pre_agent)
                and (not successor_provider.exists() or empty_cancelled)
                and not (nxt/"artifacts/evidence/result.json").exists(),
                "Successor already ran or pre-Agent cancellation not verified")
        files.append(nxt/"result.json")
        if empty_cancelled:files.extend(p for p in sorted(nxt.rglob("*")) if p.is_file() and p!=nxt/"result.json")
        if empty_pre_agent:files.extend((nxt/"config.json",nxt/"trial.log"))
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
            "reported_usage":usage,**fanout,**({"previous_transport_recovery":continued} if continued else {}),
            **({"verified_readonly_page_replay":replayed} if replayed else {}),
            "artifact_hashes":{str(f.relative_to(job)):sha256(f.read_bytes()).hexdigest() for f in files}},elapsed,meter


def reviewed_tool_transport_failure(job,directory,trial,record,review,path):
    expected,elapsed,meter=_tool_transport_evidence(job,directory,trial,record)
    require(review==expected,"Reviewed native tool-transport source evidence changed")
    return {"item":record["item"],"job":job.name,"trial":directory.name,"trial_id":trial["id"],
            "reason":REVIEWED_TOOL_TRANSPORT_REASON,"review_sha256":sha256(path.read_bytes()).hexdigest(),
            "actual_provider_requests":expected["actual_provider_requests"],"previous_agent_seconds":elapsed,
            "meter_path":str(meter)}


def review_tool_transport(job, *, page_replay=None):
    """Explicitly admit only a hash-bound, unsealed tool-transport fault for one retry."""
    job=Path(job).resolve(strict=True)
    path=job/"private/reviewed-infrastructure.json"
    require(not path.exists(),"Already reviewed")
    name=load(job/"stopped.json").get("trial","")
    require(re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",name),"Missing actual stopped trial")
    directory=job/name
    result=load(directory/"result.json")
    record=load(directory/"artifacts/evidence/result.json")
    if page_replay is not None:
        replay_path=job/"private"/READONLY_PAGE_REPLAY
        require(not replay_path.exists(),"Read-only page replay already recorded")
        replay=reproduce_undelivered_pages(job,*page_replay)
        atomic_json(replay_path,replay)
    reviewed,_,_=_tool_transport_evidence(job,directory,result,record)
    atomic_json(path,{"schema":"memebench-reviewed-infrastructure-v1","reviewed":[reviewed]})
    if page_replay is not None:bind_replay_executor(job)
    return {"item":reviewed["item"],"review_sha256":sha256(path.read_bytes()).hexdigest(),
            "actual_provider_requests":reviewed["actual_provider_requests"]}

def verified_continued_transport(job):
    """The second, distinct reviewed fault is bound to its consumed predecessor."""
    job=Path(job).resolve(strict=True)
    path=job/"private/reviewed-infrastructure.json"
    doc=load(path)
    require(doc.get("schema")=="memebench-reviewed-infrastructure-v1" and len(doc.get("reviewed",[]))==1,
            "Missing unique continuation review")
    review=doc["reviewed"][0]
    require(review.get("previous_transport_recovery") is not None
            and re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",review.get("trial","")) is not None,
            "Not a securely reviewed second transport fault")
    directory=job/review["trial"]
    verified_review=reviewed_tool_transport_failure(job,directory,load(directory/"result.json"),
        load(directory/"artifacts/evidence/result.json"),review,path)
    require(not (job/"private/tool-transport-recovery-dispatched.json").exists(),
            "Continuation recovery already dispatched")
    return verified_review,review["previous_transport_recovery"]


def verified_replayed_transport(job):
    """Verify a first distinct failure with actual independently reproduced
    undelivered read-only page bytes, not a generic nonzero output exception."""
    job=Path(job).resolve(strict=True);path=job/"private/reviewed-infrastructure.json"
    doc=load(path)
    require(doc.get("schema")=="memebench-reviewed-infrastructure-v1" and len(doc.get("reviewed",[]))==1,
            "Missing unique read-only page replay review")
    review=doc["reviewed"][0]
    require(review.get("verified_readonly_page_replay") is not None and review.get("previous_transport_recovery") is None
            and re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",review.get("trial","")) is not None,
            "Not an exact initial read-only page replay recovery")
    executor=job/"private"/READONLY_REPLAY_EXECUTOR
    require(executor.is_file(),"Missing explicit immutable replay executor receipt")
    directory=job/review["trial"]
    verified_review=reviewed_tool_transport_failure(job,directory,load(directory/"result.json"),
        load(directory/"artifacts/evidence/result.json"),review,path)
    require(not (job/"private/tool-transport-recovery-dispatched.json").exists(),
            "Read-only page recovery already dispatched")
    return verified_review,{**review["verified_readonly_page_replay"],
            "executor_sha256":sha256(executor.read_bytes()).hexdigest(),"runtime_sha256":load(executor)["runtime_sha256"]}


def verify_replayed_transport_lineage(job, resume, review):
    """First reviewed recovery must retain every independently verified
    already answered ordinal and only the exact remaining tail."""
    job=Path(job).resolve(strict=True);current=resume["retained"];lineage=resume["execution_lineage"]
    require(resume["prior_jobs"]==[str(job)] and resume["invalidated_infrastructure_attempts"]==[review]
            and current==list(range(1,review["item"]))
            and resume["missing"]==list(range(review["item"],load(job/"batch-plan.json")["size"]+1))
            and [x["item"] for x in lineage]==current and all(x["job"]==job.name for x in lineage),
            "Verified initial read-only page recovery changes accepted lineage or missing boundary")
    return sha256(json.dumps(lineage,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def verify_continued_transport_lineage(job, resume, review, predecessor):
    """The verified new plan must preserve the original accepted prefix,
    including the recovered first fault, and invalidate exactly these two
    distinct attempts. An already accepted ordinal cannot be sent again.
    """
    previous=load(Path(job)/"private/resume.json")
    current_items=resume["retained"];lineage=resume["execution_lineage"]
    expected_first=previous["invalidated_infrastructure_attempts"]
    require(len(expected_first)==1 and expected_first[0]["item"]==predecessor["item"]
            and expected_first[0]["review_sha256"]==predecessor["review_sha256"]
            and resume["invalidated_infrastructure_attempts"]==[*expected_first,review]
            and len({x["item"] for x in resume["invalidated_infrastructure_attempts"]})==2
            and current_items==list(range(1,review["item"]))
            and resume["missing"]==list(range(review["item"],load(Path(job)/"batch-plan.json")["size"]+1))
            and [x["item"] for x in lineage]==current_items
            and lineage[:len(previous["execution_lineage"])]==previous["execution_lineage"]
            and lineage[predecessor["item"]-1]["job"]==Path(job).name
            and lineage[predecessor["item"]-1]["status"]=="answered"
            and resume["prior_jobs"]==[*previous["prior_jobs"],str(Path(job).resolve(strict=True))],
            "Accepted lineage, earlier reviewed attempt or missing-case boundary differs")
    return sha256(json.dumps(lineage,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def verify_retired_transport_mcp(containers, original_id, new_name):
    """A fresh solo physical MCP is allowed only at an actual idle boundary."""
    require(re.fullmatch(r"[a-f0-9]{64}",original_id) is not None
            and re.fullmatch(r"memebench-[a-z0-9-]+-mcp",new_name) is not None
            and all(isinstance(x.get("ID"),str) and isinstance(x.get("Names"),str)
                    and x["ID"]!=original_id and x["Names"]!=new_name
                    and not x["Names"].startswith(("memebench-","case-","copy_trading_"))
                    for x in containers),
            "Original or another benchmark container still exists; no fresh evaluator admitted")


def verify_new_transport_mcp(running, original, jobroot, kernel):
    """Bind actual Docker identity, image and kernel limits, not the name."""
    state=running["State"];hc=running["HostConfig"];prior=original["mcp-server"]
    new={"image_id":running["Image"],"container_id":running["Id"],"pid":state["Pid"],
         "cpus":hc["NanoCpus"]/1e9,"memory_bytes":hc["Memory"],
         "memory_and_swap_bytes":hc["MemorySwap"],"kernel_cgroup":kernel}
    require(state["Running"] is True and new["pid"]>0 and new["container_id"]!=prior["container_id"]
            and re.fullmatch(r"[a-f0-9]{64}",new["container_id"]) is not None
            and running["Config"]["Labels"].get("org.memebench.shared-mcp-root")==str(Path(jobroot).resolve(strict=True))
            and new["image_id"]==prior["image_id"]
            and kernel is not None and verified({"main":original["main"],"mcp-server":new}),
            "Fresh physical evaluator image, owner or actual kernel limits differ")
    return {"schema":"memebench-reviewed-transport-new-mcp-v1","old_mcp":prior,"new_mcp":new}


CODEX_PARENT_COMPLETION_REASON="codex_parent_completed_with_pending_specialist"
CODEX_PARENT_COMPLETION_REVIEW="codex-parent-completion-review.json"


def _codex_parent_completion_evidence(job):
    """Exact early, unsealed native parent completion with outstanding delegation.

    A generic SDK failed terminal alone cannot distinguish an upstream failure
    from our subsequent cleanup. Require the original parent-completed event,
    an outstanding delegate call, a later unmetered child, successful tool
    dispatches, and the adapter's specific dependency rejection.
    """
    from collections import Counter
    from tasks.copy_trading_zeroshot.harbor_batch import read_verified_prior
    plan=load(job/"batch-plan.json")
    stopped=load(job/"stopped.json")
    name=stopped.get("trial","")
    require(plan.get("harness")=="codex-sdk" and plan.get("evaluation_protocol")=="local-query-artifact-native-direct-pnl-v5"
            and re.fullmatch(r"case-\d+__[a-zA-Z0-9]+",name)
            and stopped=={"trial":name,"error":"RuntimeError","provider_status":[],"model_mismatch":False},
            "Not the reviewed native Codex dependency failure")
    item=int(name[5:].split("__")[0])
    require(1<=item<=plan["size"],"Stopped ordinal is outside the original roster")
    d=job/name; e=d/"artifacts/evidence"; t=job/"private/agent-telemetry"/f"case-{item:03d}"
    m=e/"provider.jsonl"; result=load(d/"result.json"); decision=load(e/"result.json")
    require(decision.get("item")==item and decision.get("status")=="unanswered"
            and decision.get("follow") is None and decision.get("submitted_at") is None
            and decision.get("roster_sha256")==plan["roster_sha256"] and result.get("verifier_result") is None
            and (result.get("exception_info") or {}).get("exception_type")=="RuntimeError"
            and not (d/"agent/inference.json").exists(),
            "A sealed or scored answer cannot be restarted")
    phase=result["agent_execution"]
    elapsed=(_instant(phase["finished_at"])-_instant(phase["started_at"])).total_seconds()
    resources=load(d/"resources.json")
    require(0<elapsed<300 and verified(resources) and all(v.get("kernel_cgroup") is not None for v in resources.values())
            and int((d/"agent/exit-code.txt").read_text())!=0,
            "Missing early native failure or actual resource receipt")
    prompt=load(d/"agent/task-instruction.json")
    require(all(prompt.get(k)==plan[k] for k in ("task_instruction_version","task_instruction_sha256")),
            "Task instruction receipt differs")

    telemetry=(t/"provider.jsonl").read_bytes()
    require(telemetry==m.read_bytes() and (t/"native-tools.jsonl").read_bytes()==(d/"artifacts/agent/native-tools.jsonl").read_bytes(),
            "Native telemetry differs from original trial artifact")
    provider=rows(m); requested=plan["requested_model"]
    require(all(x.get("source")=="codex-sdk-turn" and x.get("requested_model")==requested
                and x.get("web_search_mode")=="disabled"
                and x.get("event") in {"native.turn.requested","native.turn.completed","native.turn.failed"}
                and x.get("role") in {"parent","coin","wallet","timing"} and x.get("request")
                and x.get("web_search_observed") is not True for x in provider),
            "Native model or provider observation differs")
    requests={};terminals={};failed=[];completed=[]
    for index,x in enumerate(provider):
        rid=x["request"]
        if x["event"]=="native.turn.requested":
            require(rid not in requests,"Duplicate native request")
            requests[rid]=x
        else:
            require(rid in requests and rid not in terminals and requests[rid]["role"]==x["role"],
                    "Missing or inconsistent native terminal")
            terminals[rid]=x
            if x["event"]=="native.turn.completed":
                u=x.get("usage",{})
                require(all(type(u.get(k)) is int and u[k]>=0 for k in ("input_tokens","cached_input_tokens","output_tokens"))
                        and u["cached_input_tokens"]<=u["input_tokens"],"Missing actual completed usage")
                completed.append((index,x))
            else:
                require(x["role"]!="parent" and not x.get("usage"),"Parent or metered child failed")
                failed.append((index,x))
    parent_only=[(i,x) for i,x in completed if x["role"]=="parent"]
    require(len(parent_only)==1 and sum(x["role"]=="parent" for x in requests.values())==1
            and set(requests)==set(terminals) and bool(failed)
            and all(i>parent_only[0][0] for i,_ in failed)
            and all(i<parent_only[0][0] for i,x in enumerate(provider) if x["event"]=="native.turn.requested"),
            "Missing parent terminal preceding unmetered child failure")
    usage=summarize([m])
    diagnostic=(d/"agent/diagnostic.txt").read_text()
    tag="RuntimeError: Adapter infrastructure: "
    require(tag in diagnostic,"Missing typed adapter diagnostic")
    detail=json.loads(diagnostic.rsplit(tag,1)[1].splitlines()[0])
    expected={"event":"codex_sdk_fault","reason":"incomplete_parent_dependencies",
              "requested_turns":len(requests),"metered_turns":len(completed)}
    require(detail=={"reason":"incomplete_parent_dependencies","diagnostics":[expected]},
            "Missing exact native dependency rejection")

    session=rows(t/"session.jsonl")
    instructions=[x for x in session if x.get("event")=="task_instruction"]
    require(len(instructions)==1 and all(instructions[0].get(k)==v for k,v in
            {"sha256":plan["task_instruction_sha256"],"version":plan["task_instruction_version"],
             "harness":"codex-sdk","model":requested,"effort":plan["reasoning_effort"]}.items())
            and session[-1].get("event")=="harness_end" and session[-1].get("status")=="failed",
            "Native session instruction or failure differs")
    def role(x):return x.get("agent","").split(":",1)[0]
    started=Counter(role(x) for x in session if x.get("event")=="turn" and x.get("status")=="started")
    ended=Counter(role(x) for x in session if x.get("event")=="turn" and x.get("status")=="completed")
    require(started==Counter(x["role"] for x in requests.values())
            and ended==Counter(x["role"] for _,x in completed)
            and all(x.get("status") in {"started","completed"} for x in session if x.get("event")=="turn"),
            "Native session turn lifecycle differs")
    parent_ends=[i for i,x in enumerate(session) if x.get("event")=="turn" and role(x)=="parent" and x.get("status")=="completed"]
    calls={(x.get("agent"),x.get("id")):x for x in session if x.get("event")=="tool_call"}
    replies={(x.get("agent"),x.get("id")):x for x in session if x.get("event")=="tool_result"}
    pending=set(calls)-set(replies)
    require(len(parent_ends)==1 and set(replies)<=set(calls) and bool(pending)
            and all(agent and item_id for agent,item_id in calls)
            and len(calls)==sum(x.get("event")=="tool_call" for x in session)
            and len(replies)==sum(x.get("event")=="tool_result" for x in session)
            and all(role(calls[k])=="parent" and calls[k].get("name")=="delegate_specialists" for k in pending)
            and all(x.get("status")=="completed" for x in replies.values())
            and all(any(x is calls[k] for x in session[:parent_ends[0]]) for k in pending)
            and not any(x.get("name")=="submit_follow" for x in session),
            "No exact pending parent delegation or other tool failure observed")
    events=rows(e/"query-events.jsonl")
    dispatch=Counter(x.get("request") for x in events if x.get("event")=="dispatch")
    begin=Counter(x.get("request") for x in events if x.get("event")=="begin_execute")
    done=Counter(x.get("request") for x in events if x.get("event")=="completed")
    require(dispatch==begin==done and all(k and n==1 for k,n in dispatch.items())
            and len(events)==3*len(dispatch),"MCP failure requires separate diagnosis")

    active={"item":item,"trial":name};mp=job/"private/mcp-evidence"
    require(load(mp/"active.json")==active==load(mp/"activate.json")
            and (mp/"result.json").read_bytes()==(e/"result.json").read_bytes(),
            "MCP case advanced or result changed")
    active_decision=load(mp/"decision.json")
    require(active_decision.get("item")==item and active_decision.get("status")=="unanswered"
            and active_decision.get("submitted_at") is None and active_decision.get("follow") is None,
            "MCP decision was already accepted")
    roster_path=job/"private/roster.json";admission_path=mp/"roster-admission.json"
    roster=load(roster_path)
    require(sha256(roster_path.read_bytes()).hexdigest()==plan["roster_sha256"]
            and sha256(admission_path.read_bytes()).hexdigest()==plan["server_roster_admission_sha256"]
            and roster["cases"][item-1]["sample_id"]==decision["sample_id"],
            "Original server roster or case identity differs")
    files=[job/"batch-plan.json",job/"native-job-input.json",roster_path,admission_path,
           d/"result.json",d/"resources.json",d/"agent/diagnostic.txt",d/"agent/exit-code.txt",d/"agent/task-instruction.json",
           e/"result.json",m,e/"query-events.jsonl",e/"query-audit.jsonl",d/"artifacts/agent/native-tools.jsonl",
           t/"session.jsonl",t/"provider.jsonl",t/"native-tools.jsonl",job/"stopped.json",
           mp/"active.json",mp/"activate.json",mp/"decision.json",mp/"result.json"]
    later=[p for p in job.glob("case-*__*") if int(p.name.split("__")[0][5:])>item]
    require(len(later)<=1,"Unexpected subsequent trial directories")
    nxt=None
    if later:
        nxt=later[0];nr=load(nxt/"result.json")
        require(int(nxt.name.split("__")[0][5:])==item+1 and nr.get("agent_execution") is None
                and (nr.get("exception_info") or {}).get("exception_type")=="CancelledError"
                and not (nxt/"artifacts/evidence/provider.jsonl").exists()
                and not (nxt/"artifacts/evidence/result.json").exists()
                and not (nxt/"agent/inference.json").exists(),
                "Successor already ran or pre-Agent cancellation not verified")
        files.append(nxt/"result.json")
        for n in ("session.jsonl","native-tools.jsonl","provider.jsonl"):
            q=job/"private/agent-telemetry"/f"case-{item+1:03d}"/n
            if q.exists():
                require(q.stat().st_size==0,"Cancelled successor contains native execution telemetry")
                files.append(q)
    chain=prior_jobs(job)
    for old_job in chain[:-1]:
        for old in old_job.glob(f"case-{item:03d}__*/artifacts/evidence/provider.jsonl"):
            require(not rows(old),"This ordinal already consumed an earlier attempt; do not retry twice")
    retained,lineage,_,invalid=read_verified_prior(chain,roster,Path(plan["configuration"]),current_commit=plan["commit"])
    require(sorted(retained)==list(range(1,item)) and all(r["status"]=="answered" for r in retained.values())
            and not invalid,"Accepted prefix is not an exact complete native cohort")
    # Every previously accepted case satisfied the original complete-dependency
    # meter condition; the narrow drain fix changes no earlier accepted score.
    meters=[]
    by_name={p.name:p for p in chain}
    for row in lineage:
        matches=list(by_name[row["job"]].glob(f"case-{row['item']:03d}__*/artifacts/evidence/provider.jsonl"))
        require(len(matches)==1,"Missing unique accepted native turn meter")
        meter=matches[0];summary=summarize([meter]);events=rows(meter)
        require(summary["native_turns_requested"]==summary["native_turns_completed"]
                and sum(x.get("event")=="native.turn.completed" and x.get("role")=="parent" for x in events)==1,
                "Accepted prefix contains incomplete or ambiguous parent dependencies")
        meters.append([row["item"],sha256(meter.read_bytes()).hexdigest()])
    digest=lambda value:sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {"schema":"memebench-reviewed-codex-parent-completion-v1","item":item,"trial":name,
            "trial_id":result["id"],"reason":CODEX_PARENT_COMPLETION_REASON,
            "decision":"invalid_infrastructure_diagnostic_retry_once","original_source":plan["commit"],
            "original_mcp_source":plan.get("mcp_source_commit",plan["commit"]),
            "roster_sha256":plan["roster_sha256"],"server_roster_admission_sha256":plan["server_roster_admission_sha256"],
            "configuration":plan["configuration"],"parent_completed":True,
            "next_trial_cancelled_before_agent":nxt.name if nxt else None,
            "previous_agent_seconds":elapsed,"reported_usage":usage,
            "unmetered_specialist_requests":len(failed),"unmetered_specialist_roles":sorted(x["role"] for _,x in failed),
            "failed_terminal_usage":"not_reported",
            "retained_cases":len(retained),"retained_lineage_sha256":digest(lineage),
            "retained_meter_set_sha256":digest(sorted(meters)),
            "artifact_hashes":{str(f.relative_to(job)):sha256(f.read_bytes()).hexdigest() for f in files}}


def verified_codex_parent_completion(job):
    """Revalidate exact host evidence; never infer or seal the old answer."""
    job=Path(job).resolve(strict=True)
    path=job/"private"/CODEX_PARENT_COMPLETION_REVIEW
    actual=load(path)
    expected=_codex_parent_completion_evidence(job)
    require(actual==expected,"Reviewed native Codex parent-completion source evidence changed")
    return {**actual,"review_sha256":sha256(path.read_bytes()).hexdigest(),
            "meter_path":str(job/actual["trial"]/"artifacts/evidence/provider.jsonl")}


def review_codex_parent_completion(job):
    """One explicit review of an unsealed native parent-completion fault."""
    job=Path(job).resolve(strict=True)
    path=job/"private"/CODEX_PARENT_COMPLETION_REVIEW
    require(not path.exists(),"Already reviewed")
    evidence=_codex_parent_completion_evidence(job)
    atomic_json(path,evidence)
    return verified_codex_parent_completion(job)


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--ordinary-status",type=Path,help="Explicit exact historical HTTP429 recovery; affirmative native account receipt required")
    mode.add_argument("--tool-transport",action="store_true",help="Explicit reviewed native MCP fanout ReadError; original provider usage retained")
    mode.add_argument("--codex-parent-completion",action="store_true",help="Explicit reviewed native Codex parent final before pending specialist completion")
    mode.add_argument("--bind-replay-executor",action="store_true",help="Bind exact compatible replay interpreter to an existing immutable page review")
    p.add_argument("--replay-undelivered-pages",nargs=2,type=Path,metavar=("SHARED","EXAMPLES"),
                   help="With --tool-transport only: independently reproduce exact read-only page audit against pinned data")
    a=p.parse_args()
    if a.replay_undelivered_pages and not a.tool_transport:p.error("Page audit replay requires explicit --tool-transport")
    if a.bind_replay_executor:out=bind_replay_executor(a.job)
    elif a.codex_parent_completion: out=review_codex_parent_completion(a.job)
    elif a.tool_transport: out=review_tool_transport(a.job,page_replay=a.replay_undelivered_pages)
    else: out=review(a.job,ordinary_status=a.ordinary_status)
    print(json.dumps(out,sort_keys=True))
