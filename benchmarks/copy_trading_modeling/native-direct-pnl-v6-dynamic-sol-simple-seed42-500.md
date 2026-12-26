# Modeling: Simple Agent × GPT-6.2 Sol Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 400 follows (80.0%), 100 skips. Realized P&L **+$39.44** on $750.76 gross capital (5.25% ROI). No timeout or unanswered signal.

| Metric | Current Sol Simple | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 400 (80.0%) | 500 (100%) |
| Gross capital | $750.760715 | $1,054.716186 |
| Realized P&L | +$39.442003 | +$67.332856 |
| ROI | 5.2536% | 6.3840% |

Independent V2 replay matches every evaluator decision. Skips avoided 53 losses ($30.098489), missed 47 positive outcomes ($57.989342), and omitted no flat outcomes. P&L was $27.890853 below the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md) with $303.955471 less gross capital. One historical cohort, not a causal result.

## Native run

Persistent native Simple Agent with direct subscription OAuth and exact returned `gpt-6.2-sol` Medium. Full evidence, shared dataset V1 / task V2, seed 42 chronological 500, fit cap 1,800 s and shared live cap 15,000 s. Progressive point-in-time history/keyset pagination; 500 legal accepted time/block boundaries matched the server-issued roster. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB; resource caps verified.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 396.531320 s |
| Live | 3,332.962570 s |
| Mean live time/task | 6.665925 s |
| Fit + live/task | 7.458988 s |
| Exact native Sol terminal / HTTP 200 | 1,269 / 1,269 |
| Input / cached input / output | 236,213,225 / 235,857,220 / 50,949 |
| Input-weighted cache hit | 99.849286% |
| Maximum individually metered input | 333,181 tokens |
| Requests over 272,000 input tokens | 266 |
| Short-rate-only estimate | $24.8072220 |
| Observed long-context surcharge | $8.1835653 |
| Base API-equivalent estimate with applicable tiers | $32.9907873 |
| Base API-equivalent task cost | 6.598157¢ |

Pinned Sol reference rates (USD per million uncached input $2, cached input $0.10, output $10) estimate base API equivalents, not invoices. The 266 over-threshold requests used 80,259,999 input / 80,193,983 cached / 6,427 output tokens; multiply applicable input rates by 2 and output by 1.5. Short rate plus observed tier surcharge reconciles exactly to the estimate above. No observed HTTP429, missing or incomplete terminal, or native context compaction. Unobserved cache-write TTL fees excluded.

## Observed evidence

All 500 explicit submissions match the evaluator. 1,291 tool starts/results matched. 26 actual history queries (13 fit, 13 live), 252 local shell calls (17 fit, 235 live; 250 exit zero, two nonzero), seven market summaries and one OHLCV; 234 live signals used at least one extra investigative tool. Private records include 27 query artifacts (1,925,890,807 bytes) and 574 working files (3,365,657,498 bytes). No causal conclusion is inferred from this tool pattern.

## Q3 matched partial comparison

This exact full native Simple Sol job is the Q3 arm, not a duplicate experiment. The matched Astra Simple500 receipt and independent replay share all 500 case identities and the same ordered roster. Pairwise anonymous outcome categories:

| Joint choice | Count | All-follow P&L of category |
|---|---:|---:|
| Both followed | 328 | +$65.126230 |
| Sol only | 72 | −$25.684227 |
| Astra only | 46 | +$10.644898 |
| Both skipped | 54 | +$17.245955 (not realized by either) |

Both totals reconcile to the published scores. The 118 different choices explain the observed P&L contrast; they do not establish a causal model ranking. Luna remains pending. All original decisions remain private.

## Reproduction

- Job `copy_trading_modeling-fcba0538006e`; [actual pinned source 40f7803](https://github.com/realTaki/memebench/tree/40f7803959b83819f3ee91e3fb748cced7ac5745); [formal analyzer](https://github.com/realTaki/memebench/blob/d45ca024f72111f5d8d35ed38d8f066512d4b712/experiments/native_score.py).
- Batch SHA-256 `17294c0fc2c9d9bfb817c6f12754874fd1e1dfa3f1398dd9192eb6eacd1dab24`; plan `a78dbed2e053d867b492651d460bdf49340c1783f036c76941ef9a5d819333ad`; evaluator `7fd8085b66f4367e755e2567b567a709555c9187c98c7236d6976dc1e98d60b5`; ledger `8184b30d17eee644406c192ac22440174efc4b4152423ef407b94ca5ea3a29eb`; accepted-time receipt `3b4cbe6ab839734e55cd05aa189eaf1638136e13edf3d01aa66677c14a52c40a`; server roster `eed7d4b006c7313d4f620f946f93a9a2e0308c2adb83023f519e4367977e45e3`; admission `e0d471787c44ce3bf8f6515dde6106edf0f113190346451f2b51cc95f0a97505`; resources `6377761a5208317ce92052f045b2c5e91f5385271bcf8e03cf76b728021ad294`.
- [Machine-readable aggregate and evidence](native-direct-pnl-v6-dynamic-sol-simple-seed42-500.json). Matching [old 200-case report](native-direct-pnl-v6-dynamic-sol-simple-seed42-200.md) remains archived. No raw decisions or private session data released.
