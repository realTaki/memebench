# Modeling: Pi Agent Session × GPT-6 Luna Medium (native v6)

**Result:** 200/200 completed decisions, 15 follow and 185 explicit no-follow. Realized P&L −$1.89, ROI −8.08%.

| Metric | Model | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 15 (7.5%) | 200 (100%) |
| Capital | $23.40 | $333.83 |
| Realized P&L | −$1.89 | +$53.49 |
| ROI | −8.08% | +16.02% |

Seed 42, 200 paper-sample signals, separate Modeling roster. The [deterministic reference](all-follow-paper-seed42-200.json) shares the verified cutoff and ordered roster identity; 100 positive, 99 negative, 1 flat. Independent replay of all 200 sealed decisions and their exact canonical rows matched the formal receipt. These results do not share the ZeroShot roster or time budget.

## Execution and resource metering

Native Harbor, one persistent Pi Agent Session, direct subscription OAuth route, requested and returned models both `gpt-6-luna` (medium). The evaluator verified all 200 chronological signal boundaries, progressive as-of history and keyset pagination, and pinned initial metadata proof. Fit limit 1,800 s, shared live limit 6,000 s; the Agent sealed fitting voluntarily. Declared resources verified (MCP 2 CPUs / 8 GB, Agent 1 CPU / 6 GB). A separate ZeroShot lane shared the MCP container; timing is not an isolated-machine comparison.

| Measurement | Value |
| --- | ---: |
| Fit | 20.202 s |
| Live | 716.510 s |
| Fit + live | 736.712 s |
| Live per signal (answer-time metric) | 3.583 s |
| Fit + live per signal | 3.684 s |
| Native Agent phase | 740.968 s |
| Completed provider terminal observations | 431 |
| Input / cached input / output tokens | 25,686,738 / 25,575,513 / 9,055 |
| Input-token-weighted cache hit | 99.5670% |
| Responses with any cached input | 430/431 |
| Base API-equivalent estimated total | $0.27140513 |
| Base API-equivalent estimated cost/signal | 0.13570256¢ |

The Pi native observer captured 431 completed terminal events with token usage; HTTP wire status/request counts were not observed and are not inferred. No context compaction event was observed in the visible session. Cost uses the [pinned canonical Luna rates](https://github.com/realTaki/memebench/blob/44434990f2ae443c82956fd863f3c9f2e65e0d15/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 0.1, cached input 0.01, output 0.5; observed 2026-12-12). Maximum metered request input 109,935 tokens, below the table's 272,000-token threshold. Cache-write premiums were not reported; this is the short-context base estimate, not a subscription charge.

## Observed behavior

The retained visible session contains 867 events and 429 matched calls/results. Fit used two history queries, one catalog/status call each, one local shell call, then seal. The live stage used 200 current-signal calls, 200 submissions, 20 history queries, two Bash calls and one status check. Twenty of the 200 live cases used tools beyond the issuance/submission/status cycle. No fitted-model file was retained.

All 15 follows occurred within ordinals 1–19. Ordinals 20–200 were 181 consecutive explicit skips; ordinals 24–200 were 177 consecutive cases with only issuance/submission/status calls, with no further history/local calls observed. This is an empirical streak, not a timeout, an implicit skip, or a claim about the model's motivation. It does not establish which Harness or model is more profitable.

## Reproduce and verify

- [Aggregate and evidence hashes](native-direct-pnl-v6-dynamic-pi-seed42-200.json); job `copy_trading_modeling-518754e58645`, execution source [4443499](https://github.com/realTaki/memebench/tree/44434990f2ae443c82956fd863f3c9f2e65e0d15).
- Formal analyzer [b9e73f3](https://github.com/realTaki/memebench/blob/b9e73f3b8e32fa9138d2b35b975b66b15244f7bf/experiments/native_score.py) validates actual source, resources, initial metadata proof, roster, 200 historical boundaries, receipt, model identity and provider usage.
- Batch SHA-256 `5f4890adf2b396aa6eea0e0e2cb4e92a5e5603dc43f9217f0c4282479fab1707`. Exact evaluator and ordered roster evidence hashes are in the aggregate. Original per-signal receipts, visible session traces and query artifacts retained privately; no source trading records, credentials or raw logs released.

Use the [canonical task and shared Harbor instructions](README.md) with authorized V1 dataset access and your own native credentials. Repetitions may differ; this report is an observation of the identified completed run.
