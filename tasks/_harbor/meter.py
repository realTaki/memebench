"""Aggregate actual unique provider terminal events; missing usage is not zero."""
import json


def summarize(paths):
    terminals, requests, turns, turn_requests = {}, {}, {}, {}
    compactions=[];resumed=[]
    for path in dict.fromkeys(paths):
        for line in path.read_text().splitlines():
            row=json.loads(line)
            if row.get('event')=='context.compaction':compactions.append(row)
            elif row.get('event')=='context.resumed':resumed.append(row)
            request=row.get('request')
            if not request:continue  # legacy inline-page cohorts have separate accounting
            if row.get('event')=='http':requests.setdefault(request,row)
            elif row.get('event')=='native.turn.requested':turn_requests.setdefault(request,row)
            elif row.get('event') in ('native.turn.completed','native.turn.failed','native.turn.interrupted'):
                if request in turns and turns[request]!=row:raise ValueError('Conflicting native turn receipt')
                turns[request]=row
            elif row.get('event') in ('response.completed','response.done','response.incomplete','response.failed'):
                if request in terminals and terminals[request]!=row:
                    raise ValueError('Conflicting actual terminal receipt')
                terminals[request]=row
    usage=[r.get('usage',{}) for r in [*terminals.values(),*turns.values()]]
    known=[u for u in usage if type(u.get('input_tokens')) is int and type(u.get('cached_input_tokens')) is int]
    inp=sum(u['input_tokens'] for u in known); cached=sum(u['cached_input_tokens'] for u in known)
    result={'http_requests':len(requests),'terminal_responses':len(terminals),
            'missing_terminal_responses':len(set(requests)-set(terminals)),
            'input_tokens_reported':sum(u['input_tokens'] for u in usage if type(u.get('input_tokens')) is int),
            'output_tokens_reported':sum(u['output_tokens'] for u in usage if type(u.get('output_tokens')) is int),
            'cache_metered_responses':len(known),'cache_missing_responses':len(usage)-len(known),
            'cache_hit_responses':sum(u['cached_input_tokens']>0 for u in known),
            'cache_metered_input_tokens':inp,'cached_input_tokens':cached,
            'cache_token_hit_rate':cached/inp if inp else None,
            'cache_request_hit_rate':sum(u['cached_input_tokens']>0 for u in known)/len(known) if known else None,
            'models':sorted({r['model'] for r in terminals.values() if isinstance(r.get('model'),str)}),
            'incomplete_responses':sum(r.get('event')=='response.incomplete' for r in terminals.values())}
    if any("status" in r for r in requests.values()):
        # Wire requests and native SDK turns are separate observation units.
        result["http_status_counts"]={str(status):sum(r.get("status")==status for r in requests.values())
                                      for status in sorted({r["status"] for r in requests.values() if type(r.get("status")) is int})}
        result["successful_http_without_terminal"]=sum(type(r.get("status")) is int and 200<=r["status"]<300 and key not in terminals for key,r in requests.items())
    if turns or turn_requests:
        result.update(native_turns_requested=len(turn_requests),native_turns_completed=sum(r.get('event')=='native.turn.completed' for r in turns.values()),
                      native_turns_failed=sum(r.get('event')=='native.turn.failed' for r in turns.values()),
                      native_turns_interrupted=sum(r.get('event')=='native.turn.interrupted' for r in turns.values()),
                      native_turns_missing=len(set(turn_requests)-set(turns)),
                      requested_models=sorted({r['requested_model'] for r in [*turn_requests.values(),*turns.values()] if isinstance(r.get('requested_model'),str)}),
                      usage_scope='native-sdk-turn',cache_request_hit_rate=None)
    # Context summary requests are real provider work already in the totals.
    # These counters describe the subset without adding the same tokens again.
    summaries=[r.get('usage',{}) for r in terminals.values() if r.get('purpose')=='context_compaction']
    if compactions or summaries or resumed:
        result.update(context_compactions_completed=sum(r.get('status')=='completed' for r in compactions),
            context_compactions_failed=sum(r.get('status')=='failed' for r in compactions),
            context_summary_wall_ms=sum(r['summary_wall_ms'] for r in compactions if type(r.get('summary_wall_ms')) is int),
            context_summary_terminal_responses=len(summaries),
            context_summary_input_tokens_reported=sum(r['input_tokens'] for r in summaries if type(r.get('input_tokens')) is int),
            context_summary_output_tokens_reported=sum(r['output_tokens'] for r in summaries if type(r.get('output_tokens')) is int),
            context_summary_usage_missing=sum(type(r.get('input_tokens')) is not int or type(r.get('output_tokens')) is not int for r in summaries),
            context_resumed_input_tokens=[r['input_tokens'] for r in resumed if type(r.get('input_tokens')) is int])
    return result

def identity_evidence(usage,harness,requested):
    """Distinguish native SDK turn observations from wire provider identity."""
    observed=usage["models"]
    if any(not (m==requested or m.startswith(requested+"-20")) for m in observed) or len(observed)>1:
        raise ValueError("Observed provider model mismatch or mixed revisions")
    if harness=="codex-sdk" and usage.get("native_turns_completed",0):
        if usage.get("requested_models")!=[requested]:
            raise ValueError("Native SDK requested model receipt mismatch")
        return observed[0] if observed else None
    if not observed or not usage["terminal_responses"]:
        raise ValueError("Native response model identity absent")
    return observed[0]
