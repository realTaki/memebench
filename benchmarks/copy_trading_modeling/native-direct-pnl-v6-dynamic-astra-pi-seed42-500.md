# Modeling: Pi × GPT-6.3 Astra Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 317 follow (63.4%), 183 skip. Realized P&L **+$71.08** on $552.37 gross capital (12.87% ROI). No timeout or unanswered signal.

| Metric | Current Astra Pi | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 317 (63.4%) | 500 (100%) |
| Gross capital | $552.374166 | $1,054.716186 |
| Realized P&L | +$71.079716 | +$67.332856 |
| ROI | 12.8680% | 6.3840% |

The independent V2 replay matches all evaluator decisions. Skips avoided 108 losing signals ($66.614798), missed 73 winners ($62.867938), and omitted two flat outcomes. The observed P&L advantage over the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md) was +$3.746860 with $502.342019 less gross capital. This is one historical cohort, not a causal result.

## Native run

Persistent native Pi with direct subscription OAuth, exact returned `gpt-6.3-astra` Medium. Full evidence, shared dataset V1 / task V2, seed 42 chronological 500, fit cap 1,800 s and shared live cap 15,000 s. Progressive point-in-time history and keyset pagination; all 500 accepted time and block boundaries match the server-issued roster. Agent 1 CPU/6 GiB; shared MCP 2 CPUs/8 GiB; resource receipt verifies caps.

| Measurement | Actual |
|---|---:|
| Fit (voluntarily sealed) | 55.822547 s |
| Live | 2,425.358661 s |
| Live time/task | 4.850717 s |
| Fit + live/task | 4.962362 s |
| Exact native terminal responses | 1,008 |
| Input / cached input / output | 124,706,878 / 124,462,702 / 19,019 |
| Input-weighted cache hit | 99.804200% |
| Maximum individually metered input | 241,155 tokens |
| Base API-equivalent estimated total | $52.4992488 |
| Base API-equivalent estimated tasks | 10.499850¢/task |

The pinned Astra rates (USD/million uncached input $8, cached $0.40, output $40) estimate base API equivalents, not billed subscription cost. Pi’s terminal observer does not expose HTTP status; zero observed missing/incomplete terminals, no observed compaction, and no fabricated HTTP success/rate-limit counts.

## Evidence use

Fit used one actual history query containing 2,000,000 prior trading rows (59,022,737 B); latest timestamp 2024-10-17 14:43:57Z preceded cutoff 14:43:57.963Z. Three local Bash commands completed successfully, and local fit code produced a 22,185,948 B aggregate. Live phase made exactly 500 current-signal calls and 500 explicit submits; no live history/local analysis tool calls. 1,007 matched tool starts/results; all 500 explicit submission Booleans match the sealed ledger. These are observed behavior, not evidence that lack of live queries caused gains.

## Reproduction

- Job `copy_trading_modeling-5a3998961530`; [actual pinned source f428878](https://github.com/realTaki/memebench/tree/f428878746a157e8b874bd0dd2ba76a34ad82ee0); [formal analyzer](https://github.com/realTaki/memebench/blob/3a95dcb7b8467f31076c69245d1677a66a5bd9c6/experiments/native_score.py).
- Batch SHA-256 `e006742badce41a3852effb0eb83f7a6d5038856e28aff83d5f935265b48591f`; plan `488576331c7754b04e03161d0a7756cd01c9712c6625c8c01f09f5810debb1fb`; evaluator `bd77f9d34a50da6a565498e5e5f303b06ce83d1ea019e73e88ed8098eab68b03`; decision ledger `5e399c03ee22d59b4a03803f5e86797ef299a95365ff7376c765880d3fa22b25`; accepted-time receipt `a4247415542402d4eaa6b68209140f5ab3e9012af198624e0e5300b86a992721`; server roster `628b697ed474a914fed72327f89611910bda5a3c41729f84bdf4c09fab835bda`; admission `9e1919b85becf01414e3c28f07b3eb7d89f398fc34568a079631f5536428d901`; resource `055a2ec76e8ef67105fe9c5b2350ea194aaff33c3c4e053036437eff1f3c7fb6`.
- [Machine-readable aggregate and verified receipts](native-direct-pnl-v6-dynamic-astra-pi-seed42-500.json). This current 500-case result replaces the matching [old 200-case chart point](native-direct-pnl-v6-dynamic-astra-pi-seed42-200.md); the earlier report remains an archival result. No raw individual decisions or session text is published.
