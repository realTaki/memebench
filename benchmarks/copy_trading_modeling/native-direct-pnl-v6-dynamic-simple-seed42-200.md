# Modeling: Simple Agent × GPT-6 Luna Medium (native v6)

**Result:** 200/200 completed decisions, all explicit no-follow. Realized P&L and invested capital are both USD 0; ROI is undefined because no capital was invested. This is one completed model run, not a timeout or an imputed failure.

| Metric | Model | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 0 (0%) | 200 (100%) |
| Capital | $0.00 | $333.83 |
| Realized P&L | $0.00 | +$53.49 |
| ROI | N/A | +16.02% |

Seed 42, 200 paper-sample signals, separate Modeling roster. The [deterministic reference](all-follow-paper-seed42-200.json) shares the verified cutoff and ordered roster identity; 100 positive, 99 negative, 1 flat. These results do not share the ZeroShot roster or time budget.

## Execution and resource metering

Native Harbor, one persistent Simple Agent, direct subscription OAuth route, requested and returned models both `gpt-6-luna` (medium profile). The evaluator verified all 200 chronological signal boundaries, progressive as-of history and keyset pagination; the initial token metadata proof is pinned. Fit limit 1,800 s, shared live limit 6,000 s; the Agent sealed fitting voluntarily. Declared resources verified (MCP 2 CPUs / 8 GB, Agent 1 CPU / 6 GB). Another ZeroShot lane shared the MCP container; do not treat timing as an isolated-machine comparison.

| Measurement | Value |
| --- | ---: |
| Fit | 11.974 s |
| Live | 666.200 s |
| Fit + live | 678.174 s |
| Live per signal (answer-time metric) | 3.331 s |
| Fit + live per signal | 3.391 s |
| Native Agent phase | 679.450 s |
| HTTP 200 / terminal responses | 413 / 413 |
| Input / cached input / output tokens | 21,759,933 / 21,657,908 / 7,692 |
| Input-token-weighted cache hit | 99.5311% |
| Responses with any cached input | 412/413 |
| Base API-equivalent estimated total | $0.23062758 |
| Base API-equivalent estimated cost/signal | 0.11531379¢ |

Cost uses the [pinned canonical Luna rates](https://github.com/realTaki/memebench/blob/0179fcdb994635e2b2e04d16786197d17fd8f928/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 0.1, cached input 0.01, output 0.5; observed 2026-12-12). Maximum metered request input 100,789 tokens, below the table's 272,000-token threshold. Cache-write premiums are not reported; this is the short-context base estimate, not a subscription charge.

## Observed behavior

The retained visible session contains 835 events and 412 matched tool calls/results. Fit used two history queries, catalog/status calls, one local shell call, and then sealed. The live stage used 200 current-signal calls and 200 explicit false submissions, two market summaries, one history query and three status checks. No fit-model file was retained. These observations describe the actual run, not its causal motivation or a general finding about Luna. A matched Terra run and additional repetitions are separate experiments.

## Reproduce and verify

- [Aggregate and evidence hashes](native-direct-pnl-v6-dynamic-simple-seed42-200.json); job `copy_trading_modeling-0163d0af9a1b`, execution source [0179fcd](https://github.com/realTaki/memebench/tree/0179fcdb994635e2b2e04d16786197d17fd8f928).
- Formal analyzer [b9e73f3](https://github.com/realTaki/memebench/blob/b9e73f3b8e32fa9138d2b35b975b66b15244f7bf/experiments/native_score.py), validated actual source, resources, initial metadata proof, roster, 200 historical boundaries, receipt, model identity and provider usage.
- Batch SHA-256 `85c9a039230ca185f5e073dec6c5fbd01212f9602959fc494adcf7281481a13e`. Exact evaluator and ordered roster evidence hashes in the aggregate. Original per-signal receipts, tool/session traces and query artifacts retained privately; no source trading records, credentials or raw logs released.

Use the [canonical task and shared Harbor instructions](README.md) with authorized V1 dataset access and your own native credentials. Repetitions may differ; this report is an observation of the identified completed run.
