"""Classify redacted adapter failures without inventing a Boolean answer."""
import json
import re

NO_ANSWER_REASONS={"invalid_final_output","missing_specialist_analysis","adapter_timeout",
                   "participant_error","unclassified_adapter_failure","legacy_unclassified_adapter_failure","legacy_unclassified_codex_failure",
                   "output_token_limit","legacy_output_token_limit","provider_blocked"}
INFRA_REASONS={"provider_blocked","provider_error","incomplete_metering","transport_closed","transport_error",
               "actual_mcp_timeout","relay_closed","relay_timeout","mcp_timeout","connection_error"}
CODEX_PARTICIPANT={"missing_final_frame":"invalid_final_output","invalid_final_output":"invalid_final_output",
                   "missing_specialist_analysis":"missing_specialist_analysis","forbidden_web_search":"participant_error",
                   "unexpected_parent_route":"participant_error","cross_role_tool":"participant_error"}
CODEX_UNRESOLVED={"sdk_turn_init_failed","sdk_turn_failed","sdk_event_stream_failed","missing_turn_completion",
                  "missing_turn_meter","specialist_launch_failed","specialist_turn_invalid","specialist_unavailable",
                  "canonical_mcp_preflight_failed","parent_launch_failed","incomplete_parent_dependencies",
                  "orchestrator_validation_failed","codex_unclassified_fault","case_deadline"}
INFRA_REASONS.update(CODEX_UNRESOLVED)
INFRA_PHASES={"mcp_setup","mcp_config","mcp_cleanup","tool_registry_validation",
              "provider_prepare","provider_request","provider_decode","provider_usage"}

def enum(value):
    return value if isinstance(value,str) and re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}",value) else None

def diagnostics(stderr):
    """Only bounded enums/counters from the adapters' own redacted diagnostics."""
    issues=[]
    for line in stderr.splitlines()[-60:]:
        source=None
        if line.startswith("Pi diagnostic: "):
            source="pi_diagnostic";line=line.removeprefix("Pi diagnostic: ")
        elif line.startswith("Pi relay failure: "):
            source="pi_relay_failure";line=line.removeprefix("Pi relay failure: ")
        try: raw=json.loads(line)
        except (TypeError,ValueError):continue
        if not isinstance(raw,dict):continue
        event=enum(raw.get("event"))
        if event=="simple_oauth_error":
            issues.append({"event":event,"phase":enum(raw.get("phase")),
                           "last_model_role":enum(raw.get("last_model_role")),
                           "leaves":[{k:enum(x.get(k)) for k in ("category","phase","phase_source","json_shape","exception_kind")}
                                     for x in raw.get("leaves",[])[:16] if isinstance(x,dict)],
                           "tool_failures":[{k:enum(x.get(k)) for k in ("tool","phase","kind","chart_category","role")}
                                     for x in raw.get("tool_failures",[])[:16] if isinstance(x,dict)]})
        elif event=="simple_provider_diagnostic":
            issues.append({"event":event,**{k:enum(raw.get(k)) for k in
                          ("failure","provider_event","response_status","incomplete_reason","stop_reason","exception_kind")},
                          "http_status":raw.get("http_status") if type(raw.get("http_status")) is int else None})
        elif source=="pi_relay_failure":
            issues.append({"event":source,"kind":enum(raw.get("kind")),"role":enum(raw.get("role")),"tool":enum(raw.get("tool"))})
        elif source=="pi_diagnostic":
            failures=[raw.get("failure"),raw.get("parent_failure"),*raw.get("specialist_failures",[])[:12]]
            clean=[]
            for f in failures:
                if not isinstance(f,dict):continue
                provider=f.get("provider") if isinstance(f.get("provider"),dict) else {}
                stats=f.get("stats") if isinstance(f.get("stats"),dict) else {}
                clean.append({**{k:enum(f.get(k)) for k in ("stage","layer","role","kind")},
                   "stop_reason":enum(stats.get("stop_reason")),
                   "provider":{k:enum(provider.get(k)) for k in ("terminal_event","response_status","incomplete_reason","error_code")},
                   "http_status":provider.get("http_status") if type(provider.get("http_status")) is int else None,
                   "signal_aborted":provider.get("signal_aborted") if type(provider.get("signal_aborted")) is bool else None})
            issues.append({"event":source,"failures":clean})
    return issues

def is_output_limit(note):
    if note["event"]=="simple_provider_diagnostic":
        return (note.get("http_status")==200 and note.get("provider_event")=="response.incomplete"
                and note.get("response_status")=="incomplete" and note.get("incomplete_reason")=="max_output_tokens")
    return False

def pi_output_limit(failure):
    p=failure.get("provider",{})
    return (failure.get("http_status")==200 and failure.get("stop_reason")=="length"
            and p.get("terminal_event")=="response.incomplete" and p.get("response_status")=="incomplete"
            and p.get("incomplete_reason")=="max_output_tokens" and failure.get("signal_aborted") is False)

SUPPORTED_RECEIPT_AUTH_MODES = ("subscription_oauth", "api_key")

def classify(parsed, stderr, rc, expected_auth_mode="subscription_oauth"):
    """Positive infra evidence blocks/resumes; a consumed attempt cannot get a better second chance."""
    parsed=parsed if isinstance(parsed,dict) else {}
    reason=enum(parsed.get("reason"))
    status=enum(parsed.get("status"))
    notes=diagnostics(stderr)
    usage=parsed.get("usage") if isinstance(parsed.get("usage"),dict) else {}
    attempted=usage.get("requests")
    metered=usage.get("metered_requests")
    actual=isinstance(metered,int) and metered>0
    if reason in CODEX_UNRESOLVED or reason in ("missing_final_frame","forbidden_web_search","unexpected_parent_route","cross_role_tool"):
        notes.append({"event":"codex_sdk_fault","reason":reason,
                      "requested_turns":attempted if type(attempted) is int and attempted>=0 else None,
                      "metered_turns":metered if type(metered) is int and metered>=0 else None})
    limit=any(is_output_limit(n) or any(pi_output_limit(f) for f in n.get("failures",[])) for n in notes)
    infra=(reason in INFRA_REASONS and not (reason=="provider_error" and limit)) or expected_auth_mode not in SUPPORTED_RECEIPT_AUTH_MODES or parsed.get("auth_mode")!=expected_auth_mode
    for n in notes:
        if n["event"]=="pi_relay_failure" or (n["event"]=="simple_provider_diagnostic" and not is_output_limit(n)):infra=True
        for leaf in n.get("leaves",[]):
            phase,category=leaf.get("phase"),leaf.get("category")
            # A documented max-output terminal can return through a generic
            # provider wrapper Stop. That is not a second infrastructure fault.
            expected_limit_wrapper=limit and phase in ("provider_request","provider_decode","agent_consume_output") and category=="contract_stop"
            if not expected_limit_wrapper and (phase in INFRA_PHASES or category in ("connection_error","os_error") or (phase in ("mcp_tool_call","mcp_transport") and category=="timeout")):
                infra=True
        for tool in n.get("tool_failures",[]):
            if tool.get("phase") in ("tool_registry","missing_page","serialize","transport") or (
               tool.get("phase")=="execute" and tool.get("kind") in ("TimeoutError","RuntimeError")):
                infra=True
        for f in n.get("failures",[]):
            if (f.get("layer")=="provider_completion" and not pi_output_limit(f)) or f.get("stage") in ("metering","inventory","transport","mcp_setup"):
                infra=True
    if limit and not infra and isinstance(attempted,int) and attempted>0:
        return "no_answer","output_token_limit",notes
    # A genuine full-case timeout is a no-answer. Short MCP/transport timeouts
    # are surfaced as errors by the adapters and handled above.
    if status=="timeout" and not infra and isinstance(attempted,int) and attempted>0:
        return "no_answer","adapter_timeout",notes
    if infra or not actual:
        return "infrastructure",reason or "unclassified_infrastructure",notes
    if reason in CODEX_PARTICIPANT:
        return "no_answer",CODEX_PARTICIPANT[reason],notes
    if reason=="participant_error":
        return "no_answer",reason,notes
    return "no_answer","unclassified_adapter_failure",notes

def receipt_is_no_answer(receipt, expected_auth_mode="subscription_oauth"):
    return (isinstance(receipt,dict) and receipt.get("status")=="no_answer" and
            receipt.get("follow") is None and expected_auth_mode in SUPPORTED_RECEIPT_AUTH_MODES and receipt.get("auth_mode")==expected_auth_mode and
            receipt.get("reason") in NO_ANSWER_REASONS and isinstance(receipt.get("usage"),dict) and
            (receipt.get("reason")!="provider_blocked" or _valid_block_receipt(receipt.get("provider_block"))))


def _valid_block_receipt(value):
    from tasks._harbor.provider_block import valid_receipt
    return valid_receipt(value)
