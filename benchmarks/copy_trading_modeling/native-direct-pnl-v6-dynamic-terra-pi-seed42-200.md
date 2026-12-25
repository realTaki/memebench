# Modeling: Pi × GPT-6.1 Terra Medium

**Result:** 200/200 completed decisions, 188 follow (94%) and 12 explicit no-follow, yielding +$52.20 realized P&L and 16.47% ROI on $316.92.

| Metric | Model | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 188 (94%) | 200 (100%) |
| Capital | $316.92 | $333.83 |
| Realized P&L | +$52.20 | +$53.49 |
| ROI | +16.47% | +16.02% |

Seed 42, 200 paper-sample signals. The [same-roster all-follow reference](all-follow-paper-seed42-200.json) shares the exact cutoff and ordered identity. Of 12 skipped signals, seven would have been profitable and five losing. Canonical replay shows the skips avoided $3.42 of losses but missed $4.71 of gains: $1.29 less realized P&L than all-follow, with $16.91 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution and resource metering

Native Harbor, one continuous Pi session, direct subscription OAuth, requested and provider-returned exact `gpt-6.1-terra`, Medium. The trusted evaluator verified all 200 chronological signal boundaries, full evidence projection, progressive as-of history with chronological keyset pagination and the initial-token metadata supplement. Fit limit 1,800 s; shared live limit 6,000 s; the Agent sealed fitting voluntarily. MCP 2 CPUs/8 GB and Agent 1 CPU/6 GB were verified. Another benchmark lane shares the MCP container, so timings are not isolated-host evidence.

| Measurement | Value |
| --- | ---: |
| Fit | 16.296 s |
| Live | 1243.931 s |
| Fit + live | 1260.227 s |
| Live per signal (answer-time metric) | 6.220 s |
| Fit + live per signal | 6.301 s |
| Native Agent phase | 1265.989 s |
| Provider terminal responses (Pi SDK) | 509 |
| Input / cached input / output tokens | 34,172,845 / 34,044,547 / 13,778 |
| Input-token-weighted cache hit | 99.6246% |
| Maximum metered input per request | 126,774 tokens |
| Base API-equivalent estimated total | $1.89941535 |
| Base API-equivalent estimated cost/signal | 0.949708¢ |

The estimate uses [pinned Terra API reference rates](https://github.com/realTaki/memebench/blob/edfd3b0ab1275fc559e548a98f5e2c90da51d460/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 1.00, cached input 0.05, output 5.00; observed 2026-12-13). All measured requests are below the 272,000-input-token long-context pricing threshold. Cache-write counters/TTL are not reported, so the displayed base estimate is not an exact tariff charge or actual subscription bill. HTTP request counts are unobserved by the SDK meter, not zero inference calls.

## Observed behavior

The retained visible session has 1,023 events and 508 matched tool calls/results. Fit called the history catalog and one history query, then sealed voluntarily. Live obtained all 200 signals and submitted exactly 200 decisions, all matching the sealed evaluator ledger. It queried history and ran Bash on 52 signals (all 52 Bash exits were zero), and made one local-file write. No tool-result errors were observed. Signals #48–#200 were all explicit follow decisions; #51–#128 were the longest span (78 signals) without a history-query or Bash call. This is an observed strategy pattern, not a missing/deceptively auto-filled verdict or proof of the model's private reasoning. It performed additional analysis on other signals. Pi's persisted telemetry did not report per-session compaction counts; absence of a recorded count is not a claim of zero compaction.

## Provenance

- Job `copy_trading_modeling-e3e49b3efa32`, execution source [edfd3b0](https://github.com/realTaki/memebench/tree/edfd3b0ab1275fc559e548a98f5e2c90da51d460).
- [Formal analyzer ce8829f](https://github.com/realTaki/memebench/blob/ce8829f852ab9689d95ea243f900ebe5a50ab25a/experiments/native_score.py) and independent canonical replay verified source, profile, roster, resources, exact prompt, actual model identity, chronological boundaries, full projection and 200 accepted decisions. The expanded reporting registry is tested against all 24 GPT native task/profile combinations; it does not change scoring or the registered experimental contrasts.
- Batch SHA-256 `a0d92aa7b8a64960f42131045191e899f6c7e1736721054b8b606094dc543278`. Evidence commitments and aggregate observations are in the [aggregate](native-direct-pnl-v6-dynamic-terra-pi-seed42-200.json). Private per-signal/session/raw data are not published.

Follow the [canonical task and Harbor instructions](README.md) with authorized V1 data and native credentials to reproduce a new run. Repetitions may differ.
