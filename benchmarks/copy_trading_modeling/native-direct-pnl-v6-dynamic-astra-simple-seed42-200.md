# Modeling: Simple Agent × GPT-6.3 Astra Medium

**Result:** 200/200 completed decisions, 143 follow (71.5%) and 57 explicit no-follow, yielding +$55.56 realized P&L and 25.44% ROI on $218.41. This exact full-evidence run is also the [Q3 Modeling Astra arm](../../experiments/Q3-model-comparison/README.md); it need not be rerun merely to reuse the same result.

| Metric | Agent | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 143 (71.5%) | 200 (100%) |
| Capital | $218.41 | $333.83 |
| Realized P&L | +$55.56 | +$53.49 |
| ROI | +25.44% | +16.02% |

Seed 42, 200 paper-sample signals. The [same-roster all-follow reference](all-follow-paper-seed42-200.json) shares the exact cutoff and ordered identity. Of 57 skipped signals, 26 would have been profitable and 31 losing. Canonical replay shows the skips avoided $12.31 of losses but missed $10.24 of gains: $2.07 net more realized P&L than all-follow, with $115.42 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution and resource metering

Native Harbor, one continuous Simple Agent session, direct subscription OAuth, requested and provider-returned exact `gpt-6.3-astra`, Medium. The trusted evaluator verified all 200 chronological signal boundaries, full evidence projection, progressive as-of history with chronological keyset pagination and initial-token metadata. Fit limit 1,800 s; shared live limit 6,000 s. Fitting was voluntarily sealed at 82.25 s, so the hard fit cutoff was not exercised. MCP 2 CPUs/8 GiB and Agent 1 CPU/6 GiB were verified. A shared-compatible host lane was available; this report does not claim isolated-host performance.

| Measurement | Value |
| --- | ---: |
| Fit | 82.247 s |
| Live | 2733.403 s |
| Fit + live | 2815.650 s |
| Live per signal (answer-time metric) | 13.667 s |
| Fit + live per signal | 14.078 s |
| HTTP 200 / provider terminal responses | 590 / 590 |
| HTTP 429 / same-session recovered | 37 / 37 |
| Input / cached input / output tokens | 49,954,905 / 49,770,229 / 15,391 |
| Input-token-weighted cache hit | 99.6303% |
| Maximum metered input per request | 174,074 tokens |
| Base API-equivalent estimated total | $22.00113960 |
| Base API-equivalent estimated cost/signal | 11.00057¢ |

There was one recovery in fit and 36 in live, all in the same persistent session. The actual retry waits totaled 441.786 s (fit 6.994, live 434.792), and intervening outage wall time totaled 549.053 s (fit 15.631, live 533.422). Those intervals are already included in measured phase durations, not subtracted. Recoveries produced no final timeout or no-answer. The estimate uses [pinned Astra API reference rates](https://github.com/realTaki/memebench/blob/3f91bd57ac79d4e90af82e76d1a3184df20b6c39/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 8.00, cached input 0.40, output 40.00; observed 2026-12-12). All metered requests fall below the 272,000-input-token long-context pricing threshold. Rejected attempts' token usage and cache-write TTL charges are unobserved, so the short-context base estimate is not an exact tariff charge or subscription bill.

## Observed behavior and resources

The retained visible session has 1,335 events and 590 matched tool calls/results. The model made a fitting history query of 5,000,000 rows (135.64 MB) and six local-shell calls. A 43.73 MB fitted pickle was written and read during fit. Direct live reading of that pickle was not observed; live local wallet analysis did use the current as-of query artifacts. The first live claim arrived 2.272 s after live began, then the first accepted answer took 2.500 s from claim.

The Agent claimed and submitted all 200 signals, with 90 distinct signals receiving additional investigation: 67 live history-query calls and 67 local-shell calls (62 distinct signals each), 44 market-summary calls and two OHLCV calls. All 200 explicit Booleans match the durable evaluation ledger. Across fit and live, 71 local-shell results had exit code zero and two had exit code one (one fit, one live); the Agent continued to complete all decisions. No reported terminal/provider failure remained. The longest same-decision streak was 23 follow decisions (#91–#113). No native Simple compaction completion was observed; this does not imply a general context-policy advantage.

Retained query artifacts: 71 files, 838.16 MB total, largest 183.37 MB. Agent work artifacts: 274.58 MB. Maximum recorded history-query wall time 72.437 s, local-shell wall time 14.178 s. Two cgroup samples showed observed memory peaks of 7.522 GB MCP and 3.188 GB Agent (decimal GB, not guaranteed final peaks) and zero OOM/kill counts at those samples. The trace establishes supplied-evidence and local-tool use, not private reasoning or an experimentally validated strategy.

## Provenance

- Job `copy_trading_modeling-a516f48d5a21`, source [3f91bd5](https://github.com/realTaki/memebench/tree/3f91bd57ac79d4e90af82e76d1a3184df20b6c39), exact source SHA in aggregate.
- [Formal analyzer ce8829f](https://github.com/realTaki/memebench/blob/ce8829f852ab9689d95ea243f900ebe5a50ab25a/experiments/native_score.py) and independent canonical replay verified source, model identity, profile, roster, exact task instruction, resource limits, chronological boundaries, evidence projection and 200 accepted decisions.
- Batch SHA-256 `cf177f887a18963bdc026b57637b2491641ffba2a72f33fba9e89093439a0112`. Evidence commitments and aggregate observations in the [aggregate](native-direct-pnl-v6-dynamic-astra-simple-seed42-200.json); private per-signal/session/raw data are not published.

Follow the [canonical task and Harbor instructions](README.md) with authorized V1 data and native credentials to reproduce a new run. Q3 paired contrasts remain separate from this single complete arm. Repetitions may differ.
