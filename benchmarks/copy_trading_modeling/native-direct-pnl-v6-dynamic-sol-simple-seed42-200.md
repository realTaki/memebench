# Modeling: Simple Agent × GPT-6.2 Sol Medium

**Result:** 200/200 completed decisions, 153 follow (76.5%) and 47 explicit no-follow, yielding +$48.38 realized P&L and 18.89% ROI on $256.06. This exact full-evidence run is also the [Q3 Modeling Sol arm](../../experiments/Q3-model-comparison/README.md); it need not be rerun merely to reuse the same result.

| Metric | Agent | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 153 (76.5%) | 200 (100%) |
| Capital | $256.06 | $333.83 |
| Realized P&L | +$48.38 | +$53.49 |
| ROI | +18.89% | +16.02% |

Seed 42, 200 paper-sample signals. The [same-roster all-follow reference](all-follow-paper-seed42-200.json) shares the exact cutoff and ordered identity. Of 47 skipped signals, 19 would have been profitable and 28 losing. Canonical replay shows the skips avoided $14.21 of losses but missed $19.32 of gains: $5.11 less realized P&L than all-follow, with $77.77 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution and resource metering

Native Harbor, one continuous Simple Agent session, direct subscription OAuth, requested and provider-returned exact `gpt-6.2-sol`, Medium. The trusted evaluator verified all 200 chronological signal boundaries, full evidence projection, progressive as-of history with chronological keyset pagination and initial-token metadata. Fit limit 1,800 s; shared live limit 6,000 s. Fitting was voluntarily sealed at 523.09 s, so the hard fit cutoff was not exercised. MCP 2 CPUs/8 GiB and Agent 1 CPU/6 GiB were verified. The shared-compatible execution topology does not establish isolated-host performance.

| Measurement | Value |
| --- | ---: |
| Fit | 523.089 s |
| Live | 2800.331 s |
| Fit + live | 3323.420 s |
| Live per signal (answer-time metric) | 14.002 s |
| Fit + live per signal | 16.617 s |
| HTTP 200 / provider terminal responses | 704 / 704 |
| HTTP 429 / same-session recovered | 23 / 23 |
| Input / cached input / output tokens | 89,716,085 / 89,479,859 / 54,318 |
| Input-token-weighted cache hit | 99.7367% |
| Maximum metered input per request | 223,572 tokens |
| Base API-equivalent estimated total | $9.96361790 |
| Base API-equivalent estimated cost/signal | 4.981809¢ |

There were two recoveries in fit and 21 in live, all in the same persistent session. Actual retry waits totaled 304.829 s (fit 14.989, live 289.840); outage wall time totaled 376.976 s (fit 36.784, live 340.192). They are already included in measured phase durations, not subtracted. No final timeout or no-answer resulted. The estimate uses [pinned Sol API reference rates](https://github.com/realTaki/memebench/blob/74a481614d74e71625f098016a2d5f6afc7e121b/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 2.00, cached input 0.10, output 10.00; observed 2026-12-12). Measured requests fall below the 272,000-input-token long-context pricing threshold. Rejected attempts' token usage and cache-write TTL charges are unobserved; this is a base equivalent, not an exact tariff charge or subscription bill.

## Observed modeling and evidence use

The retained visible session has 1,531 events with 717 matched tool calls/results. Fit made six history-query and 28 shell calls. The retained Agent work contains four fitted Joblib model files. During live answering, 175 calls to the saved local script that loads fitted Joblib model(s) and predicts were observed (175/175 exit zero), spanning 160 distinct scored signals. The Agent also made 99 live history-query calls over 86 distinct signals, three market-summary and one OHLCV call. In all, 160 distinct signals received extra investigation in addition to the initial signal. No private model files were executed again for this audit.

Six fit shell calls returned exit code two and one history-query result was non-JSON text; neither prevented 200 accepted decisions. All 200 explicit Booleans match the durable evaluation ledger, with longest same-decision streak 13 follow decisions (#46–#58). No Simple compaction completion was recorded. Retained query artifacts totaled 991.83 MB, Agent work 1,465.91 MB (decimal MB). Maximum observed history-query wall time 36.984 s; local shell 15.079 s. This is observed model-workflow evidence, not proof of a general predictive strategy or inaccessible private reasoning.

## Provenance

- Job `copy_trading_modeling-f304682355b6`, execution source [74a4816](https://github.com/realTaki/memebench/tree/74a481614d74e71625f098016a2d5f6afc7e121b).
- [Formal analyzer ce8829f](https://github.com/realTaki/memebench/blob/ce8829f852ab9689d95ea243f900ebe5a50ab25a/experiments/native_score.py) and independent canonical replay verified source, model identity, profile, roster, exact instruction, resource limits, chronological boundaries, evidence projection and 200 accepted decisions.
- Batch SHA-256 `b53753c5aa0ec3e83feb2cf2f4b673eadeb0fcd39023bebc761d5c5c8a28ada7`. Evidence commitments and aggregate observations in the [aggregate](native-direct-pnl-v6-dynamic-sol-simple-seed42-200.json); private per-signal/session/raw data remain unpublished.

Follow the [canonical task and Harbor instructions](README.md) with authorized V1 data and native credentials to reproduce a new run. The [matched Q3 Modeling analysis](../../experiments/Q3-model-comparison/native-modeling-v6-matched-results.json) reuses this and the Luna/Astra runs. Repetitions may differ.
