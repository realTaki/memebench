"""Aggregate actual unique provider terminal events; missing usage is not zero."""
import json


def summarize(paths):
    terminals, requests = {}, {}
    for path in paths:
        for line in path.read_text().splitlines():
            row=json.loads(line)
            request=row.get('request')
            if not request:continue  # legacy inline-page cohorts have separate accounting
            if row.get('event')=='http':requests.setdefault(request,row)
            elif row.get('event') in ('response.completed','response.done','response.incomplete','response.failed'):
                if request in terminals and terminals[request]!=row:
                    raise ValueError('Conflicting actual terminal receipt')
                terminals[request]=row
    usage=[r.get('usage',{}) for r in terminals.values()]
    known=[u for u in usage if type(u.get('input_tokens')) is int and type(u.get('cached_input_tokens')) is int]
    inp=sum(u['input_tokens'] for u in known); cached=sum(u['cached_input_tokens'] for u in known)
    return {'http_requests':len(requests),'terminal_responses':len(terminals),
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
