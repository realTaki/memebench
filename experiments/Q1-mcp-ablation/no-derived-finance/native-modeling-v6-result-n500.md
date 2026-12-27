# Q1 Modeling · no-derived-finance · Luna Medium / Simple Agent · 500 cases

**Completed 500/500:** 2 follows (0.4%), **+$0.87** realized simulated P&L and 20.73% ROI on $4.19 gross capital. This is a restricted-evidence Q1 result, not a mainline leaderboard point. The high ROI is calculated on very little capital.

| Metric | Same-roster full evidence | No derived finance | All-follow reference |
| --- | ---: | ---: | ---: |
| Scored signals | 500 | 500 | 500 |
| Followed | 1 (0.2%) | 2 (0.4%) | 500 (100%) |
| Gross capital | $4.000000 | $4.191810 | $1,054.716186 |
| Realized P&L | +$0.604676 | +$0.868945 | +$67.332856 |
| ROI | 15.1169% | 20.7296% | 6.3840% |
| Successful structured market/history read coverage | 3/500 (0.6%) | 5/500 (1.0%) | N/A |

The independent exact V2 replay matches the [same-roster full control](../../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md), with three changed decisions (one follow→skip, two skip→follow); there were no common follows. Paired P&L difference **+$0.264270** and ROI difference +5.612713 percentage points. The descriptive mint-cluster 95% case-mix P&L interval is [−$1.65, +$2.24] (406 clusters, 10,000 paired draws, seed 42). Follow-rate interval [−0.41, +0.97] pp; the ROI interval [+1.40, +6.93] pp is conditional on the 5,466 draws in which both arms invested. Omitting the largest absolute flip only as a post-hoc diagnostic yields −$0.44; omitting the two largest gives +$0.17 and leaves the full arm with zero invested capital, so its ROI and the ROI difference are undefined. Primary scores retain all 500. The [all-follow reference](../../../benchmarks/copy_trading_modeling/all-follow-paper-seed42-500-v2.md) exceeded the restricted arm by $66.46.

## Actual treatment and observed behavior

The evaluator masks only supplied derived financial evidence, preserving the same tools, entry and lifecycle facts, legal raw trade history, and permitted local computation. All 500 initial signal claims matched the full control exactly. The one observed restricted market-summary result matched the exact registered projection of the full control's response for the same signal; no OHLCV call was made. Raw trading history was genuinely available through six retained query Parquet files (318,992 bytes), with eight local work files (2,967 bytes). One unsupported/unavailable fit query returned a generic unstructured tool error, followed by successful raw trading history and a voluntary fit seal. Four recorded local shell calls all exited zero.

The selected trace contained 1,016 matched tool call/result pairs including all 500 claims and explicit submissions. The full trace used successful structured market/history on 3 of 500 live signals; the mask used 5 of 500 (one market-summary case overlapping five raw trading-history cases), using precisely the same counting rule as prior Q1 comparisons. At signal 7, the restricted Agent obtained raw trading history and performed a local computation before explicitly submitting false. From signals 8–500, it only claimed and submitted false, with **494 consecutive genuine skips from signal 7 onward**. The 493 later claim/submit-only signals are distinct from the analyzed seventh signal. All 500 actual ordinal/boolean pairs matched the accepted evaluator ledger. No recorded decision rationale explains the streak, and the observed meter and evaluator receipts provide no evidence of a provider/runner failure producing defaults. The trace does not justify steering the Agent or substituting another strategy.

Both conditions use a persistent native Luna Medium Simple Agent on the same chronological cohort, prompt, proof and registered projection source. They are distinct stochastic runs with differing executable source and actual peer exposure. Even though one derived market summary was demonstrably withheld, the small paired outcome difference and sparse investigation do not identify a causal effect of removing derived finance. The case-mix interval does not measure repeat-run variability.

## Execution and metering

Direct native Simple Agent, exact returned `gpt-6-luna` Medium via subscription OAuth. Agent 1 CPU/6 GiB and MCP 2 CPU/8 GiB verified; fit cap 1,800 s and shared live cap 15,000 s. Voluntary fit seal; all 500 accepted time/block boundaries and native submissions verified.

| Measurement | Actual |
| --- | ---: |
| Fit | 10.944564 s |
| Live | 2,156.711042 s |
| Fit + live | 2,167.655607 s |
| Mean live/task | 4.313422 s |
| HTTP 200 / exact Luna terminals | 1,015 / 1,015 |
| Input / cached input / output | 125,563,641 / 125,318,445 / 19,636 |
| Input-weighted cache hit | 99.804724% |
| Max individually metered input | 242,154 |
| Reference API-equivalent estimated total | $1.28752205 |
| Estimated cost/task | 0.257504¢ |

No observed compaction, 429, missing/incomplete terminal, timeout or unanswered case. All metered inputs below the pinned 272,000-token long-context threshold. Reference Luna input rates USD/million uncached $0.10, cached $0.01, output $0.50. Not actual subscription billing.

## Reproducibility

- Masked job `copy_trading_modeling-1f1e92d047dd`; [actual source 09ad168](https://github.com/realTaki/memebench/tree/09ad168001c54671adc0709fbe27c2ec95b4936d); control job `copy_trading_modeling-d76042410d29`, pinned source `52f747c325cb73d234c2e120b9f807f5084f5b70`, batch `03fc31da9228d283bef463bb11cbbfd366614941804ce0ab583e9d368591e1d7`; shared MCP source `6b7cb547514a2ead5521666b68c0c3862dfefef0`.
- Batch SHA-256 `1d153238cd16582b886d06fca90d42790867b06d5d1aa89e4fc60f7971605af4`; plan `f66fc0fe16c7c4281a952ee6d754cdab6f8c0d38fa6e297a1341e47851d37a24`; evaluator `4a8fb7062baff464fe6cfa47c403f404f62179604fe38ad8ec094b61cbbd700f`; ledger `a0d9dc218589a7c47283216482d022bd2762d57a2d6df713430c4acda425a4f8`; accepted-times `829dff11373dcf08db80c05b1b6475397965dec9dbe50646c65ae854d234114a`; roster `078cf4e3a52bc6f9dd3de2f0995e49148d83b4e5d6f2321844a14fd86161c3ec`; admission `b8027aaeadfc529ba8283180b4444a527dcc27e62a76b194ccad551491d4af14`; resources `6683eb32f3289d1bf6e4a0b2f72e3ae4155f66ad9b98260b7d3bd752d1f15eed`.
- [Canonical analyzer](https://github.com/realTaki/memebench/blob/a441c770403bc5b58126b6147aa1bed2931100f8/experiments/native_score.py), [machine-readable aggregate and matched proof](native-modeling-v6-result-n500.json). No raw decisions, private session content or private identifiers released.
