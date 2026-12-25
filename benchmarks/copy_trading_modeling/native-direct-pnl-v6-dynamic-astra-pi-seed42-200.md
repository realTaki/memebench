# Modeling: Pi × GPT-6.3 Astra Medium

**Result:** 200/200 completed decisions, 62 follow (31%) and 138 explicit no-follow, yielding +$51.17 realized P&L and 66.33% ROI on $77.15.

| Metric | Model | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 62 (31%) | 200 (100%) |
| Capital | $77.15 | $333.83 |
| Realized P&L | +$51.17 | +$53.49 |
| ROI | +66.33% | +16.02% |

Seed 42, 200 paper-sample signals. The [same-roster all-follow reference](all-follow-paper-seed42-200.json) shares the exact cutoff and ordered identity. Of 138 skipped signals, 67 would have been profitable and 71 losing. Canonical replay shows the skips avoided $34.77 of losses but missed $37.09 of gains: $2.31 less realized P&L than all-follow, with $256.68 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution and resource metering

Native Harbor, one continuous Pi session, direct subscription OAuth, requested and provider-returned exact `gpt-6.3-astra`, Medium. The trusted evaluator verified all 200 chronological signal boundaries, full evidence projection, progressive as-of history with chronological keyset pagination and the initial-token metadata supplement. Fit limit 1,800 s; shared live limit 6,000 s; the Agent sealed fitting voluntarily. MCP 2 CPUs/8 GB and Agent 1 CPU/6 GB were verified. Another benchmark lane shares the MCP container, so timings are not isolated-host evidence.

| Measurement | Value |
| --- | ---: |
| Fit | 68.540 s |
| Live | 1083.417 s |
| Fit + live | 1151.957 s |
| Live per signal (answer-time metric) | 5.417 s |
| Fit + live per signal | 5.760 s |
| Native Agent phase | 1159.574 s |
| Provider terminal responses (Pi SDK) | 452 |
| Input / cached input / output tokens | 31,240,266 / 31,115,091 / 11,537 |
| Input-token-weighted cache hit | 99.5993% |
| Maximum metered input per request | 123,822 tokens |
| Base API-equivalent estimated total | $13.9089164 |
| Base API-equivalent estimated cost/signal | 6.954458¢ |

The estimate uses [pinned Astra API reference rates](https://github.com/realTaki/memebench/blob/e3a3ad0c737b1bd3bcb38ab6e16ba63626fdfcc3/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 8.00, cached input 0.40, output 40.00; observed 2026-12-12). All measured requests are below the 272,000-input-token long-context pricing threshold. Cache-write counters/TTL and any rejected-request usage are not reported, so the displayed base estimate is not an exact tariff charge or actual subscription bill. Pi's native SDK terminal meter does not expose HTTP status or rate-limit counts: these are unknown rather than zero.

## Observed behavior

The retained visible session has 911 events and 451 matched tool calls/results. Fit called the history catalog, three history queries, four Bash actions and one local-file write, then sealed voluntarily. Live obtained all 200 signals and submitted exactly 200 decisions, all matching the sealed evaluator ledger. It made 22 history queries on 19 distinct signals, nine Bash calls, eight market-summary calls and two local-file writes, with at least one additional query or local action on 26 signals. All 13 Bash exits (fit and live) were zero; no tool-result errors were observed. The longest same-decision streak is signals #185–200 (16 explicit no-follow decisions); #42–70 is the longest span (29 signals) without a recorded extra query or local action. This is an observed tool-use and decision pattern, not a missing verdict, an automatic fallback, or an explanation of the model's private reasoning. The standard current-signal tool remains available throughout. Pi's persisted telemetry did not report per-session compaction counts; an absent count is not a claim of zero compaction.

Private retained query artifacts: 25 files, 136,095,842 bytes, largest 50,525,044 bytes. Three retained local files total 3,062 bytes. The longest actual recorded query wall time was 27.291 seconds, Bash 6.612 seconds. Retained files and session are not reproduced in this aggregate.

## Provenance

- Job `copy_trading_modeling-d25a53e136e2`, execution source [e3a3ad0](https://github.com/realTaki/memebench/tree/e3a3ad0c737b1bd3bcb38ab6e16ba63626fdfcc3), MCP source [74a4816](https://github.com/realTaki/memebench/tree/74a481614d74e71625f098016a2d5f6afc7e121b).
- [Formal analyzer ce8829f](https://github.com/realTaki/memebench/blob/ce8829f852ab9689d95ea243f900ebe5a50ab25a/experiments/native_score.py) and independent canonical replay verified source, profile, roster, resources, exact prompt, actual model identity, chronological boundaries, full projection and all 200 accepted decisions.
- Batch SHA-256 `e3fa8b43ad94950642d09aeeb909d9620e48c251fc5e1e00c77420151e1345e3`. Evidence commitments and aggregate observations are in the [aggregate](native-direct-pnl-v6-dynamic-astra-pi-seed42-200.json). Private per-signal/session/raw data are not published.

Follow the [canonical task and Harbor instructions](README.md) with authorized V1 data and native credentials to reproduce a new run. Repetitions may differ.
