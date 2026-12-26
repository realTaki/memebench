# ZeroShot: Pi × GPT-6.1 Terra Medium

**Result:** 200/200 explicit completed decisions, 117 follow (58.5%) and 83 skip. Realized P&L **+$30.96** on $245.25 gross capital (12.62% ROI). No timeout, no-answer, replacement or resumed decision.

| Metric | Current Terra Pi | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 117 (58.5%) | 200 (100%) |
| Gross capital | $245.251780 | $402.458056 |
| Realized P&L | +$30.956666 | +$29.171245 |
| ROI | 12.6224% | 7.2483% |

Independent replay matched all 200 native scores and the [deterministic all-follow reference](all-follow-paper-seed42-200.md). The 83 skips avoided 47 losing signals ($29.713120) and missed 36 profitable ones ($27.927699), exceeding all-follow by $1.785421 with $157.206276 less gross capital. This is a single historical cohort, not a forecast or causal result.

## Execution and usage

Native Pi Agent Session 1.8.0, direct subscription OAuth, exact requested and provider-returned `gpt-6.1-terra`, Medium. One fresh Agent per scored trial, 300-second deadline and full point-in-time evidence. Seed 42 / 200 paper-sample cases, task dataset V1, shared dataset V1; actual MCP-server-admitted roster and initial metadata proof verified. The 200 resource receipts verify Agent 1 CPU/6 GiB and single physical shared MCP 2 CPUs/8 GiB, swap zero. No out-of-protocol reruns.

| Measurement | Value |
|---|---:|
| Native Agent phase total | 3,782.383737 s |
| Mean Agent phase per scored task | 18.911919 s |
| Median Agent phase per task | 16.918494 s |
| Mean accepted-submission latency | 18.729340 s |
| Native SDK completed terminal responses | 482 |
| Input / cached input / output tokens | 3,647,871 / 2,499,417 / 36,581 |
| Input-token-weighted cache hit | 68.517143% |
| Maximum individually reported input | 15,161 tokens |
| Recorded native compactions | 0 |
| Base API-equivalent estimated total | $1.45632985 |
| Base API-equivalent estimated cost/task | 0.728165¢ |

The [pinned Terra reference rates](https://github.com/realTaki/memebench/blob/eb9d40ba230a145dbc68583b16a49c53f34d23f5/tasks/copy_trading_zeroshot/api_reference_rates.json) are USD per million uncached input 1.00, cached input 0.05, and output 5.00 (observed 2026-12-13). No recorded input reaches the 272,000 long-context threshold. Underlying HTTP statuses, rate-limited wire retries, rejected usage and cache-write TTL are unobserved by the SDK; no completed-response gap or incomplete response was observed. These estimates are base API equivalents, not actual subscription billing.

## Observed evidence use

All 200 selected explicit native and evaluator Booleans match the accepted ledger. Every case used MCP, with 1,300 matched completions; 318 query-artifact receipts across 188 cases. There were 52 matched local tool start/result pairs in 50 trials (40 reads, 12 Bash calls, all Bash exit zero); Python-shaped calls in 11 cases, OHLCV calls in 18. Literal command paths are sanitized, so exact local file linkage is not observed. Longest equal-decision streak nine. These observations describe behavior, not causal effects.

## Reproduction

- Job `copy_trading_zeroshot-8d4f4ca1d842`; [actual source/participant/MCP eb9d40b](https://github.com/realTaki/memebench/tree/eb9d40ba230a145dbc68583b16a49c53f34d23f5).
- Cohort SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`; batch `e55534e3f8674b41c1eef466663e8698df3a18ee9c6a92139e094b400ad37b70`; ledger `76c56d2e684c88c049e6bdd23615050fb6b073038cb2eb0d7df9e5234c836502`; plan `34ec57abb6587fbdd25701b683e1180345df9d420b54e9e4103bfdc861c1d983`; server roster admission `c43ae2625e1627a02b1ae5f617e09fe7a315ce88c6e09177c1eec8639734ee9e`.
- [Machine-readable aggregate and evidence commitments](native-direct-pnl-v5-terra-pi-seed42-200.json), [formal analyzer](https://github.com/realTaki/memebench/blob/226762b06e2a9039e7a73d0490655961f7c391f1/experiments/native_score.py) and [canonical run instructions](../../tasks/copy_trading_zeroshot/README.md). Terra Pi is a full benchmark comparator, not a new Q1–Q4 arm. Individual decisions, raw session records and credentials are not published.
