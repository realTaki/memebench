# Modeling: Simple Agent × GPT-6.1 Terra Medium

**Result:** 200/200 completed decisions, 152 follow (76%) and 48 explicit no-follow, yielding +$62.58 realized P&L and 24.68% ROI on $253.60. This is the completed fresh run after the earlier interrupted 184-decision attempt; no earlier trial, response or partial score is included.

| Metric | Model | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 152 (76%) | 200 (100%) |
| Capital | $253.60 | $333.83 |
| Realized P&L | +$62.58 | +$53.49 |
| ROI | +24.68% | +16.02% |

Seed 42, 200 paper-sample signals. The [same-roster all-follow reference](all-follow-paper-seed42-200.json) shares the exact cutoff and ordered identity. Of the 48 skipped signals, 21 would have been profitable and 27 losing. Independent canonical replay shows that the skips avoided $19.45 of losses while missing $10.36 of gains, for +$9.09 net improvement compared with all-follow, using $80.23 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution and resource metering

Native Harbor, one continuous Simple Agent session, direct subscription OAuth, requested and provider-returned exact `gpt-6.1-terra`, Medium. The trusted evaluator verified all 200 chronological signal boundaries and progressive as-of history with keyset pagination and the initial-token metadata supplement. Fit limit 1,800 s; shared live limit 6,000 s; the Agent sealed fitting voluntarily. MCP 2 CPUs/8 GB and Agent 1 CPU/6 GB were verified. A separate ZeroShot lane shares the MCP container, so timing is not isolated-host evidence.

| Measurement | Value |
| --- | ---: |
| Fit | 15.858 s |
| Live | 3896.512 s |
| Fit + live | 3912.370 s |
| Live per signal (answer-time metric) | 19.483 s |
| Fit + live per signal | 19.562 s |
| Native Agent phase | 3914.162 s |
| HTTP 200 / provider terminal responses | 802 / 802 |
| Input / cached input / output tokens | 87,885,711 / 87,670,889 / 29,149 |
| Input-token-weighted cache hit | 99.7556% |
| Maximum metered input per request | 212,419 tokens |
| Base API-equivalent estimated total | $4.74411145 |
| Base API-equivalent estimated cost/signal | 2.372056¢ |

The estimate uses [pinned Terra API reference rates](https://github.com/realTaki/memebench/blob/86859c78a238f5ff1f9a5e56555060999add9f97/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 1.00, cached input 0.05, output 5.00; observed 2026-12-13). All measured requests are below the 272,000-input-token long-context pricing threshold. Cache-write counters/TTL are not reported, so the displayed base estimate is not an exact tariff charge or actual subscription bill.

## Observed behavior

The retained visible session contains 1,611 events and 803 matched tool calls/results. Fit made one history query and one local-shell call, then voluntarily sealed. Live execution obtained each of 200 signals and submitted exactly 200 decisions; there were 199 history-query calls and 199 local-shell calls. The Agent's recorded calls indicate substantive use of the supplied history and local tools; they do not establish its private reasoning or a particular strategy. No context-compaction completion or provider recovery event was observed in this complete run.

## Provenance

- Job `copy_trading_modeling-8ba01428d62f`, execution source [86859c7](https://github.com/realTaki/memebench/tree/86859c78a238f5ff1f9a5e56555060999add9f97).
- Formal analyzer [edfd3b0](https://github.com/realTaki/memebench/blob/edfd3b0ab1275fc559e548a98f5e2c90da51d460/experiments/native_score.py) and independent replay verified the source, roster, resources, prompt, actual model identity, receipts and 200 accepted decisions.
- Batch SHA-256 `a79220ead414b96f0e65585bfeadd27502de8f7f20a2cdaa1aece0d1a4ed770b`. Remaining evidence hashes are in the [aggregate](native-direct-pnl-v6-dynamic-terra-simple-seed42-200.json). Private per-signal, session and raw data files are not published.

Follow the [canonical task and Harbor instructions](README.md) with authorized V1 data and native credentials to reproduce a new run. Repetitions may differ.
