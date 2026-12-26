# Modeling: Simple Agent × GPT-6.3 Astra Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 374 follow (74.8%), 126 skip, realized P&L **+$75.77** on $745.14 gross capital (10.17% ROI). No timeout, no-answer, replacement or replayed participant run.

| Metric | Current Astra Simple | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 374 (74.8%) | 500 (100%) |
| Gross capital | $745.142849 | $1,054.716186 |
| Realized P&L | +$75.771127 | +$67.332856 |
| ROI | 10.1687% | 6.3840% |

The independently replayed 500 decisions match the evaluator exactly. Skipping 71 losing, 54 profitable and one flat signal avoided $54.470737 in losses and missed $46.032466 in gains; realized P&L was $8.438271 higher than all-follow with $309.573336 less gross capital. The [same admitted V2 all-follow reference](all-follow-paper-seed42-500-v2.md) was independently replayed and its economic fields and aggregate outcomes verified identical to the original V1 reference. This is a historical, single-cohort comparison, not causal inference or future profitability.

## Protocol, time and metering

One persistent native Simple Agent with direct subscription OAuth, exact requested and returned `gpt-6.3-astra` Medium. Full evidence, official task V2/shared V1, seed 42 chronological 500, fit up to 1,800 s and shared live deadline 15,000 s, progressive point-in-time history with keyset pagination. All 500 accepted timestamps/cutoff blocks match the sealed server-issued chronological roster and unique decisions. Agent 1 CPU/6 GiB, physical shared MCP 2 CPUs/8 GiB, swap zero; resource receipt verified.

| Measurement | Value |
|---|---:|
| Fit phase (voluntarily sealed) | 48.463059 s |
| Live phase | 5,477.018570 s |
| Total fit + live | 5,525.481629 s |
| Mean live time/task (leaderboard) | 10.954037 s |
| Mean fit + live/task | 11.050963 s |
| Observed HTTP 200 / native terminal | 1,358 / 1,358 |
| Input / cached input / output tokens | 159,019,698 / 158,496,336 / 43,873 |
| Input-token-weighted cache hit | 99.670882% |
| Maximum individually metered input | 252,431 tokens |
| Base API-equivalent estimated total | $69.3403504 |
| Base API-equivalent estimated task cost | 13.868070¢ |

The [pinned Astra reference rates](https://github.com/realTaki/memebench/blob/eb9d40ba230a145dbc68583b16a49c53f34d23f5/tasks/copy_trading_zeroshot/api_reference_rates.json), USD per million uncached input 8.00, cached input 0.40, output 40.00, are used only for a base API-equivalent estimate, not actual subscription billing. All observed individual requests fall below 272,000 input tokens; no HTTP 429, missing/incomplete terminal or native fault was observed. Cache-write TTL fees are unobserved. One normal native context compaction took 33.856 s (248,241 input, 248,071 cached, 1,474 output; resumed input 9,067) already included in recorded totals and phases, not added twice.

## Observed evidence use

The persistent Agent made one successful fit-stage statistical aggregation and twelve successful updates during live answering. The actual local commands and retained scripts show parquet reads, grouped aggregation and pickle writes; they are not evidence of a particular learned estimator. The updates occurred before ordinals 201, 254, 370, 391, 417, 452, 477 and 496–500. The unchanged progressive as-of policy bound each claimed signal.

There were 1,667 matched session tool starts/results; all 500 explicit submission Booleans match the evaluator's ledger. 182 live signals used additional investigation; 148 history, 152 local-shell, 163 market summary and 127 OHLCV (overlapping counts). Across both phases 163 shell commands ended, 161 exit zero and two exit one. All submissions completed; longest equal-decision streak was 35 follows. Maximum observed history-query wall time was 112.376 s within the shared live phase. These traces establish behavior, not a causal link to returns.

## Reproduction and experiment reuse

- Job `copy_trading_modeling-8abd9696af5a`; [actual pinned source eb9d40b](https://github.com/realTaki/memebench/tree/eb9d40ba230a145dbc68583b16a49c53f34d23f5); [formal analyzer](https://github.com/realTaki/memebench/blob/f428878746a157e8b874bd0dd2ba76a34ad82ee0/experiments/native_score.py).
- Batch SHA-256 `bfd0b2339656bda39d2dcf2f2c52136e58ce65e301c02bfda0cf8c77b7c06814`; ledger `7a84610eb3924f2567d79b6904437898b7b0546d41cf8ca2ccb6d11eb225ce24`; accepted-time receipt `c94ad90867b927b6d21d0104726cc1c360879b98027c5727c55d1391477cc6bc`; V2 roster `8f75c57d8e2cf170ac8db89a36d520c585f7e65e29552738308184ec1d423021`; server admission `e78fecd10252509c67e5adc44235799a60c2f80a61cb6ad39b1f5b67a5d00940`.
- [Machine-readable aggregate and evidence commitments](native-direct-pnl-v6-dynamic-astra-simple-seed42-500.json). The exact full-evidence mainline N500 Astra Simple result is also the [Q3 Astra arm](../../experiments/Q3-model-comparison/README.md#current-modeling-v6--n500-comparison); no duplicate inference. Current paired contrasts await Luna and Sol N500. The old [N200 report](native-direct-pnl-v6-dynamic-astra-simple-seed42-200.md) remains separately available and is not compared directly. Individual decisions and private raw/session data are not published.
