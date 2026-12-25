# Modeling: Codex SDK × GPT-6 Luna Medium (native v6)

**Result:** 200/200 completed decisions, 5 follow and 195 explicit no-follow, yielding +$2.05 realized P&L and 40.90% ROI on $5.00 invested. ROI is not total profit.

| Metric | Model | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 5 (2.5%) | 200 (100%) |
| Capital | $5.00 | $333.83 |
| Realized P&L | +$2.05 | +$53.49 |
| ROI | +40.90% | +16.02% |

Seed 42, 200 paper-sample signals, separate Modeling roster. The [deterministic reference](all-follow-paper-seed42-200.json) shares the verified cutoff and ordered roster identity; 100 profitable, 99 losing, 1 flat. Independent replay of all 200 sealed decisions and exact canonical rows matched the formal receipt. Of the 195 skipped, 97 would have been profitable, 97 losing, 1 flat. Under the same deterministic replay, skips avoided $47.37 in losses but missed $98.81 in gains; realized P&L is $51.44 below all-follow while committing $328.83 less capital. No inference about actual investment outcomes outside the benchmark follows from this counterfactual replay.

## Execution and resource metering

Native Harbor, one persistent Codex SDK thread, direct subscription OAuth, requested model `gpt-6-luna` with medium effort. The native SDK does not expose returned-model identity at the wire level; it is recorded as unknown, rather than inferred from the request. The evaluator verified all 200 chronological signal boundaries, progressive as-of history and keyset pagination, with pinned initial-token metadata. Fit limit 1,800 s, shared live limit 6,000 s; the Agent sealed fitting voluntarily. Declared resources verified (MCP 2 CPUs / 8 GB, Agent 1 CPU / 6 GB). A separate ZeroShot lane shared the MCP container; timing is not an isolated-machine comparison.

| Measurement | Value |
| --- | ---: |
| Fit | 28.261 s |
| Live | 303.253 s |
| Fit + live | 331.514 s |
| Live per signal (answer-time metric) | 1.516 s |
| Fit + live per signal | 1.658 s |
| Native Agent phase | 335.790 s |
| Completed native SDK turns | 1 |
| Input / cached input / output tokens | 667,719 / 629,811 / 4,298 |
| Input-token-weighted cache hit | 94.3228% |
| Base API-equivalent estimated total | $0.01223791 |
| Base API-equivalent estimated cost/signal | 0.006118955¢ |

The meter reports one complete native SDK turn including all internal tool exchanges; it does not report the number or status of HTTP requests or their individual context lengths. A 667,719-token aggregate is not a single 667,719-token request. The base API-equivalent estimate uses the [pinned canonical Luna rates](https://github.com/realTaki/memebench/blob/77b762b75552e1434cbb8a343588313cb81700d5/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 0.1, cached input 0.01, output 0.5; observed 2026-12-12). Because per-request lengths are unobserved, this is a short-context base estimate, not a verified long-context price or actual subscription charge. Native web search was explicitly disabled in the pinned profile and no web-search event was observed in the native turn.

## Observed behavior

The retained visible session has 1,234 events and 610 matched tool calls/results. Fit used two history queries, one catalog/status call each, one current-signal call and then seal. During live, the Agent called `current_signal`, `token_market_summary` and `submit_follow` for all 200 signals, plus two history queries and one local command in one case, and one status call. No fitted-model file was retained. The longest consecutive explicit-skip streak was 88 (ordinals 113–200).

The [Simple](native-direct-pnl-v6-dynamic-simple-seed42-200.md) and [Pi](native-direct-pnl-v6-dynamic-pi-seed42-200.md) Luna runs used different observed tool patterns and followed 0 and 15 signals, respectively. Calling the market summary on every signal is evidence of tool use, not evidence of detailed analysis, learned strategy, or causal superiority. Each run is one observed trajectory on the same Modeling roster.

## Reproduce and verify

- [Aggregate and evidence hashes](native-direct-pnl-v6-dynamic-codex-seed42-200.json); job `copy_trading_modeling-fe48b8987c0e`, execution source [77b762b](https://github.com/realTaki/memebench/tree/77b762b75552e1434cbb8a343588313cb81700d5).
- Formal analyzer [b9e73f3](https://github.com/realTaki/memebench/blob/b9e73f3b8e32fa9138d2b35b975b66b15244f7bf/experiments/native_score.py) validates actual source, resources, initial metadata proof, roster, 200 historical boundaries, receipt, native SDK requested-model identity and provider usage.
- Batch SHA-256 `b08206d0312c23ee79353f772b8f5e9b16e6d11b1e1649656b100e0b7cb778a9`. Evaluator and ordered roster evidence hashes are in the aggregate. Original per-signal receipts, visible session traces and query artifacts remain private; no source trading records, credentials or raw logs are released.

Use the [canonical task and shared Harbor instructions](README.md) with authorized V1 dataset access and your own native credentials. Repetitions may differ; this report is an observation of the identified completed run.
