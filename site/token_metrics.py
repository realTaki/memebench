#!/usr/bin/env python3
"""Verify or refresh leaderboard token fields from its linked native reports.

No provider calls or billing inference. Run from the repository root:
  python3 site/token_metrics.py
  python3 site/token_metrics.py --write
An isolated page can be verified against the unchanged reports with --html.
"""
import argparse
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import html
import json
from pathlib import Path
import re

ARTICLE = re.compile(r'<article\b[^>]*\bdata-arm="[^"]+"[^>]*>.*?</article>', re.S)
REPORT = re.compile(r'href="https://github\.com/realTaki/memebench/blob/main/(benchmarks/copy_trading_(?:zeroshot|modeling)/native-direct-[^"]+)\.md"')
ATTR = re.compile(r'\bdata-([a-z-]+)="([^"]*)"')
TOKEN_ATTR = re.compile(r' data-token-(?:input|output|cached|cache-metered|scope|source-sha256)="[^"]*"')
TOKEN_METRIC = re.compile(r'\n          +<div class="token-stat">.*?</div>')
TOKEN_NOTE = re.compile(r'\n          <p class="cost-explainer token-explainer">.*?</p>')


def count(value):
    return value if type(value) is int and value >= 0 else None


def selected_usage(report, task):
    return ((report.get('observations') or {}).get('selected_all_scored_usage') or {}
            if task == 'ZeroShot' else report.get('provider_usage') or {})


def token_data(section):
    usage = section.get('usage', {})
    i, o, c, m = (count(usage.get(k)) for k in ('input_tokens_reported', 'output_tokens_reported',
                                                 'cached_input_tokens', 'cache_metered_input_tokens'))
    # Missing metering stays unknown. Cached input is a subset of input, not an
    # additional resource. A cache rate needs an observed, nonzero input base.
    if i is None or o is None or i + o <= 0 or not count(section.get('meter_files_present')):
        i = o = None
    if i is None or c is None or m is None or not (0 < m <= i and c <= m):
        c = m = None
    scope = 'sdk-turn' if usage.get('usage_scope') == 'native-sdk-turn' else 'terminal'
    return i, o, c, m, scope


def metric_text(i, o, c, m, n):
    if i is None or o is None:
        return 'Unknown (cache unknown)'
    avg = (Decimal(i + o) / n).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    cache = ('cache unknown' if c is None or m is None else
             f'{(Decimal(100) * c / m).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):.2f}%')
    return f'{avg:,} ({cache})'


def effective_metric_text(i, o, c, m, n):
    """Only subtract cache for a complete reported input denominator."""
    if (any(type(v) is not int for v in (i,o,c,m,n))
            or n <= 0 or i < 0 or o < 0 or i + o <= 0
            or not 0 <= c <= m == i):
        return 'N/A'
    avg = (Decimal(i-c+o) / n).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    return f'{avg:,}'


def refresh(text, repo):
    seen = set()
    receipts = []
    def replace(match):
        article = match.group()
        tag = article.split('>', 1)[0]
        attrs = dict(ATTR.findall(tag))
        task = attrs['task']
        n = int(attrs['cases'])
        assert task in ('ZeroShot', 'Modeling') and n == (200 if task == 'ZeroShot' else 500)
        source = REPORT.search(article)
        if not source:
            raise ValueError(f'Missing native source report for {attrs["arm"]}')
        path = repo / (source.group(1) + '.json')
        assert path not in seen
        seen.add(path)
        raw = path.read_bytes()
        report = json.loads(raw)
        assert report.get('count', report.get('cohort_size')) == n
        assert report['metrics']['realized_pnl_usd'] == float(attrs['pnl'])
        section = selected_usage(report, task)
        i, o, c, m, scope = token_data(section)
        if c is not None and m is not None:
            recorded = section['usage'].get('cache_token_hit_rate')
            if recorded is not None:
                assert abs(recorded - c/m) <= 1e-12
        fields = {'input': i, 'output': o, 'cached': c, 'cache-metered': m,
                  'scope': scope, 'source-sha256': hashlib.sha256(raw).hexdigest()}
        tag = TOKEN_ATTR.sub('', tag)
        tag += ''.join(f' data-token-{k}="{"" if v is None else v}"' for k,v in fields.items())
        article = tag + '>' + article.split('>', 1)[1]
        article = TOKEN_METRIC.sub('', article)
        article = TOKEN_NOTE.sub('', article)
        row = (f'            <div class="token-stat"><dt>Uncached input + output/task</dt><dd>{effective_metric_text(i,o,c,m,n)}</dd></div>\n'
               f'            <div class="token-stat"><dt>Reported tokens/task (cache hit)</dt><dd>{metric_text(i,o,c,m,n)}</dd></div>')
        assert article.count('</dl>') == 1
        article = article.replace('          </dl>', row + '\n          </dl>')
        note = ('Reported selected scored attempts.' if task == 'ZeroShot' else
                'Reported fit + live over 500 cases.')
        note += (' SDK whole-turn totals; individual requests unobserved.' if scope == 'sdk-turn' else
                 ' Native terminal totals; unreported usage unknown.')
        usage = section.get('usage', {})
        missing = count(usage.get('missing_terminal_responses'))
        if missing:
            note += f' {missing} missing terminal records unmetered.'
        provider_errors = report.get('provider_observation', {}).get('provider_error_counts')
        if isinstance(provider_errors, dict):
            errors = sum(v for v in provider_errors.values() if count(v) is not None)
            if errors:
                note += f' {errors} provider errors have unobserved usage.'
        missing_files = count(section.get('meter_files_missing'))
        if missing_files:
            note += f' {missing_files} meter files absent.'
        if i is not None and m is not None and m < i:
            note += f' Cache meter covers {m:,} of {i:,} reported input tokens.'
        note += ' Cache hit = cached / cache-metered input. Uncached + output uses the full scored denominator and requires complete reported input cache coverage; not compute or billing.'
        article = article.replace('          <a href=', f'          <p class="cost-explainer token-explainer">{html.escape(note)}</p>\n          <a href=', 1)
        receipts.append({'report':str(path.relative_to(repo)), 'arm':attrs['arm'], 'task':task,'cases':n,
                         'pnl':float(attrs['pnl']), **fields, 'metric':metric_text(i,o,c,m,n)})
        return article
    result = ARTICLE.sub(replace, text)
    assert len(receipts) == 24, f'Expected the full 24 native mainline arms, got {len(receipts)}'
    assert {t:sum(r['task']==t for r in receipts) for t in ('ZeroShot','Modeling')} == {'ZeroShot':12,'Modeling':12}
    return result, receipts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--html', type=Path)
    p.add_argument('--write', action='store_true')
    p.add_argument('--receipt', type=Path)
    args = p.parse_args()
    repo = args.repo.resolve()
    page = args.html or repo / 'site/index.html'
    old = page.read_text()
    result, receipts = refresh(old, repo)
    if args.write:
        page.write_text(result)
    elif result != old:
        raise SystemExit('Leaderboard token fields are out of sync with linked native reports')
    if args.receipt:
        args.receipt.write_text(json.dumps(receipts,indent=2)+'\n')
    print(f'Verified {len(receipts)} native report token fields (full scored denominators); no inference.')


if __name__ == '__main__':
    main()
