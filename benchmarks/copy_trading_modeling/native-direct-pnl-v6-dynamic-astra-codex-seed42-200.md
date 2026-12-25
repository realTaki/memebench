# Modeling: Codex SDK × GPT-6.3 Astra Medium

**Result:** 200/200 completed decisions, 95 follow (47.5%) and 105 explicit no-follow, yielding +$43.58 realized P&L and 26.61% ROI on $163.77.

| Metric | Agent | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 95 (47.5%) | 200 (100%) |
| Capital | $163.77 | $333.83 |
| Realized P&L | +$43.58 | +$53.49 |
| ROI | +26.61% | +16.02% |

Seed 42, 200 paper-sample signals. The [same-roster all-follow reference](all-follow-paper-seed42-200.json) shares the exact cutoff and ordered identity. Of 105 skipped signals, 50 would have been profitable and 55 losing. Canonical replay shows the skips avoided $30.85 of losses but missed $40.76 of gains: $9.91 less realized P&L than all-follow, with $170.06 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution and resource metering

Native Harbor, one continuous Codex SDK session, direct subscription OAuth, requested `gpt-6.3-astra`, Medium. The SDK receipts expose the requested model, not an independently observed provider-returned model; that field remains null. The trusted evaluator verified all 200 chronological signal boundaries, full evidence projection, progressive as-of history with chronological keyset pagination and initial-token metadata. Fit limit 1,800 s; shared live limit 6,000 s; the Agent sealed fitting voluntarily. MCP 2 CPUs/8 GB and Agent 1 CPU/6 GB were verified. A separate ZeroShot lane shares the MCP container, so timings are not isolated-host evidence.

| Measurement | Value |
| --- | ---: |
| Fit | 300.326 s |
| Live | 699.809 s |
| Fit + live | 1000.135 s |
| Live per signal (answer-time metric) | 3.499 s |
| Fit + live per signal | 5.001 s |
| Native Agent phase | 1022.424 s |
| Native SDK turns requested / completed | 1 / 1 |
| Input / cached input / output tokens | 4,857,206 / 4,769,871 / 14,911 |
| Input-token-weighted cache hit | 98.2019% |
| Maximum individual request input | Unobserved |
| Base API-equivalent estimated total | $3.20306840 |
| Base API-equivalent estimated cost/signal | 1.601534¢ |

One completed SDK turn can contain many provider requests. Wire-request count, HTTP status, rate-limit counts, per-request context lengths and cache-write TTL are unobserved. The cost estimate uses [pinned Astra short-context reference rates](https://github.com/realTaki/memebench/blob/e3a3ad0c737b1bd3bcb38ab6e16ba63626fdfcc3/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 8.00, cached input 0.40, output 40.00; observed 2026-12-12). This is a base equivalent, not an exact tariff charge or subscription bill. Long-context charges cannot be resolved from aggregate SDK telemetry.

## Observed behavior

The recorded visible session has 2,301 events with all 1,139 tool calls matched to results. Fit made 25 history queries and 44 local commands, then voluntarily sealed. Live made 200 current-signal calls, 421 history queries, 227 local commands and exactly 200 explicit Boolean submissions. Every scored signal had a history query and local command execution. Eleven intermediate commands had nonzero exits (seven fit, four live; three were exit 143 from invocations of background prediction servers). These did not cause an incomplete accepted decision. Eleven further commands were recorded after evaluation completed. All 200 explicit submissions match the durable ledger.

The retained fitted pickle is 383,447 bytes. Three retained versions of the local Python predictor contain both a pickle-loading call and prediction code. Visible live request/reply commands called the corresponding three shell scripts 30, 80 and 90 times respectively, exactly once for each of the 200 scored signals; all 200 exited zero and each returned valid JSON with a prediction field, with no timeout text. These observations establish actual reusable local model execution rather than an unverified claim that the Agent fitted a model. The audit did not execute or unpickle the retained private model.

The longest equal-decision streak was 17 explicit no-follow decisions (#155–171). This is an observed outcome, not an explanation of private reasoning. Native web search was configured disabled in the SDK request and completion and no web search was observed in the completed turn. Compaction counters were not reported.

Private retained query artifacts: 446 files, 1,085,964,348 bytes; largest 37,298,029 bytes. Ninety-nine retained local files total 1,337,747,238 bytes. The longest recorded history-query wall time was 20.998 s. Background command lifetimes overlap the evaluation phases, so command durations cannot be summed into answer time.

## Provenance

- Job `copy_trading_modeling-4eb51a13c4d0`, execution source [e3a3ad0](https://github.com/realTaki/memebench/tree/e3a3ad0c737b1bd3bcb38ab6e16ba63626fdfcc3), MCP source [74a4816](https://github.com/realTaki/memebench/tree/74a481614d74e71625f098016a2d5f6afc7e121b).
- [Formal analyzer ce8829f](https://github.com/realTaki/memebench/blob/ce8829f852ab9689d95ea243f900ebe5a50ab25a/experiments/native_score.py) and independent canonical replay verified the exact source, profile, roster, resources, task instruction, requested model, chronological boundaries, full projection and all 200 accepted decisions.
- Batch SHA-256 `559e80c25b66f1ea5acf5f3f99b420c713f2576299b414ab9bfc258b963aaf79`. Evidence commitments and aggregate observations are in the [aggregate](native-direct-pnl-v6-dynamic-astra-codex-seed42-200.json). Private per-signal/session/raw data are not published.

Follow the [canonical task and Harbor instructions](README.md) with authorized V1 data and native credentials to reproduce a new run. Repetitions may differ.
