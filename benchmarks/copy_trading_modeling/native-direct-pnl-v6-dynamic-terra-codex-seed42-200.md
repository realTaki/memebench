# Modeling: Codex SDK × GPT-6.1 Terra Medium

**Result:** 200/200 completed decisions, 68 follow (34%) and 132 explicit no-follow, yielding +$17.97 realized P&L and 17.58% ROI on $102.23.

| Metric | Agent | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 68 (34%) | 200 (100%) |
| Capital | $102.23 | $333.83 |
| Realized P&L | +$17.97 | +$53.49 |
| ROI | +17.58% | +16.02% |

Seed 42, 200 paper-sample signals. The [same-roster all-follow reference](all-follow-paper-seed42-200.json) shares the exact cutoff and ordered identity. Of 132 skipped signals, 65 would have been profitable, 66 losing and one flat. Canonical replay shows the skips avoided $32.99 of losses but missed $68.51 of gains: $35.52 less realized P&L than all-follow, with $231.60 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution and resource metering

Native Harbor, one continuous Codex SDK session, direct subscription OAuth, requested `gpt-6.1-terra`, Medium. The SDK receipts expose the requested model, not an independently observed provider-returned model; that field remains null. The trusted evaluator verified all 200 chronological signal boundaries, full evidence projection, progressive as-of history with chronological keyset pagination and initial-token metadata. Fit limit 1,800 s; shared live limit 6,000 s; the Agent sealed fitting voluntarily. MCP 2 CPUs/8 GB and Agent 1 CPU/6 GB were verified. A separate ZeroShot lane shares the MCP container, so timings are not isolated-host evidence.

| Measurement | Value |
| --- | ---: |
| Fit | 72.846 s |
| Live | 2321.347 s |
| Fit + live | 2394.193 s |
| Live per signal (answer-time metric) | 11.607 s |
| Fit + live per signal | 11.971 s |
| Native Agent phase | 2400.849 s |
| Native SDK turns requested / completed | 1 / 1 |
| Input / cached input / output tokens | 4,935,866 / 4,884,814 / 10,068 |
| Input-token-weighted cache hit | 98.9657% |
| Maximum individual request input | Unobserved |
| Base API-equivalent estimated total | $0.34563270 |
| Base API-equivalent estimated cost/signal | 0.172816¢ |

One completed SDK turn can contain many provider requests. Wire-request count, per-request context lengths, and cache-write TTL are unobserved; the cost estimate uses [pinned Terra short-context reference rates](https://github.com/realTaki/memebench/blob/d2522b4c8e0885523325587e8fcfaa30f79b640a/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 1.00, cached input 0.05, output 5.00; observed 2026-12-13). This is a base equivalent, not an exact tariff charge or subscription bill. Long-context charges cannot be resolved from aggregate SDK telemetry.

## Observed behavior

The recorded visible session has 1,613 events with 786 tool calls and 785 matched results. Fit made two history queries and four local commands, then voluntarily sealed. In live execution it made 202 current-signal calls (including repeats), 201 history queries, 158 local commands, 12 market-summary calls and exactly 200 Boolean submissions. Every one of the 200 scored signals had a history query; 158 also had local command execution. All 162 recorded command exits were zero. One market-summary call lacks a matching persisted result, a session-observation gap; no reported tool-result failures or incomplete accepted decisions were observed. All 200 explicit submissions match the durable evaluation ledger. The longest equal-decision streak was 11 no-follow decisions (#57–#67). The trace establishes supplied-evidence and local-tool use but not private reasoning. Native web search was configured disabled, and no web-search event appeared in the completed SDK turn. Compaction counters were not reported.

## Provenance

- Job `copy_trading_modeling-addf1dad7585`, execution source [d2522b4](https://github.com/realTaki/memebench/tree/d2522b4c8e0885523325587e8fcfaa30f79b640a).
- [Formal analyzer ce8829f](https://github.com/realTaki/memebench/blob/ce8829f852ab9689d95ea243f900ebe5a50ab25a/experiments/native_score.py) and independent canonical replay verified the exact source, profile, roster, resources, task instruction, requested model, chronological boundaries, full projection and 200 accepted decisions.
- Batch SHA-256 `92ca1856dc11f56fe5ab27561c1bb2459b552b272aa64f3757a63687b47378d4`. Evidence commitments and aggregate observations are in the [aggregate](native-direct-pnl-v6-dynamic-terra-codex-seed42-200.json). Private per-signal/session/raw data are not published.

Follow the [canonical task and Harbor instructions](README.md) with authorized V1 data and native credentials to reproduce a new run. Repetitions may differ.
