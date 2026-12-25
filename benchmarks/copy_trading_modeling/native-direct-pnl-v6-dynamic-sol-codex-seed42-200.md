# Modeling: Codex SDK × GPT-6.2 Sol Medium

**Result:** 200/200 completed decisions, 156 follow (78%) and 44 explicit no-follow, yielding +$45.63 realized P&L and 18.70% ROI on $244.01.

| Metric | Agent | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 156 (78%) | 200 (100%) |
| Capital | $244.01 | $333.83 |
| Realized P&L | +$45.63 | +$53.49 |
| ROI | +18.70% | +16.02% |

Seed 42, 200 paper-sample signals. The [same-roster all-follow reference](all-follow-paper-seed42-200.json) shares the exact cutoff and ordered identity. Of 44 skipped signals, 19 would have been profitable and 25 losing. Canonical replay shows the skips avoided $14.55 of losses but missed $22.41 of gains: $7.86 less realized P&L than all-follow, with $89.82 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution and resource metering

Native Harbor, one continuous Codex SDK session, direct subscription OAuth, requested `gpt-6.2-sol`, Medium. The SDK receipts expose the requested model, not an independently observed provider-returned model; that field remains null. The trusted evaluator verified all 200 chronological signal boundaries, full evidence projection, progressive as-of history with chronological keyset pagination and initial-token metadata. Fit limit 1,800 s; shared live limit 6,000 s; the Agent sealed fitting voluntarily. MCP 2 CPUs/8 GB and Agent 1 CPU/6 GB were verified. A separate ZeroShot lane shares the MCP container, so timings are not isolated-host evidence.

| Measurement | Value |
| --- | ---: |
| Fit | 747.232 s |
| Live | 465.517 s |
| Fit + live | 1212.749 s |
| Live per signal (answer-time metric) | 2.328 s |
| Fit + live per signal | 6.064 s |
| Native Agent phase | 1228.764 s |
| Native SDK turns requested / completed | 1 / 1 |
| Input / cached input / output tokens | 5,590,119 / 5,508,319 / 31,033 |
| Reported reasoning output tokens | 13,122 |
| Input-token-weighted cache hit | 98.5367% |
| Maximum individual request input | Unobserved |
| Base API-equivalent estimated total | $1.0247619 |
| Base API-equivalent estimated cost/signal | 0.512381¢ |

One completed SDK turn can contain many provider requests. Wire-request count, HTTP status, rate-limit counts, individual input lengths and cache-write TTL are unobserved. The cost estimate uses [pinned Sol short-context reference rates](https://github.com/realTaki/memebench/blob/31d2acc6d3efc2b9c7f6ccf4193ea4ff0a510eb6/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 2.00, cached input 0.10, output 10.00; observed 2026-12-12) and does not double-add the reported reasoning component of output. This is a base equivalent, not a tariff charge or actual subscription bill. Any long-context charges cannot be resolved from aggregate SDK telemetry.

## Observed behavior

The recorded visible session has 2,198 events with 1,091 tool calls and 1,088 matched results. The three trace gaps are a history query and command during fitting, and a non-prediction command during the start of live evaluation. Fit made 23 history-query calls and 55 local command calls; seven of the recorded fit commands had nonzero exits (five exit 1 and two exit 127). Live made 200 current-signal calls, 400 history queries, 202 local commands and 200 explicit Boolean submissions. One further command occurred after completion. Every scored signal had live history and a local command; all 201 matched live command exits were zero. All 200 explicit submissions match the durable evaluator ledger.

Two retained Joblib files total 507,438 bytes. The retained Python predictor loads the models and predicts; the live scorer's 200 actual `score_request.py` client calls span all 200 scored signals, every call exited zero and returned valid JSON with a prediction Boolean. All 200 predictions exactly match the final explicit Agent submissions. This establishes observed fitted-model reuse rather than an inference from a file's existence; the audit did not execute or unpickle the retained private models.

The longest same-decision streak was 17 explicit follow decisions (#48–64). Native web search was configured disabled in both SDK request and completion, and no web search was observed in the completed turn. Compaction counters were not reported. The visible evidence establishes interface use and accepted decisions, not explanations of the model's private reasoning.

Private retained query artifacts: 423 files, 1,858,632,356 bytes; largest 140,615,198 bytes. Fifty-eight retained local files total 1,417,210,503 bytes. The longest observed history-query wall time was 24.563 s; the longest command wall time was 187.413 s. The raw files and sessions are not published.

## Provenance

- Job `copy_trading_modeling-98ca3016820e`, execution source [31d2acc](https://github.com/realTaki/memebench/tree/31d2acc6d3efc2b9c7f6ccf4193ea4ff0a510eb6), MCP source [74a4816](https://github.com/realTaki/memebench/tree/74a481614d74e71625f098016a2d5f6afc7e121b).
- [Formal analyzer ce8829f](https://github.com/realTaki/memebench/blob/ce8829f852ab9689d95ea243f900ebe5a50ab25a/experiments/native_score.py) and independent canonical replay verified the exact source, profile, roster, resources, task instruction, requested model, chronological boundaries, full projection and all 200 accepted decisions.
- Batch SHA-256 `b2a00faf1391785f270d3fa57a9b2a8c71043dddaf9abb407fe15f908ee621a6`. Evidence commitments and aggregate observations are in the [aggregate](native-direct-pnl-v6-dynamic-sol-codex-seed42-200.json). Private per-signal/session/raw data are not published.

Follow the [canonical task and Harbor instructions](README.md) with authorized V1 data and native credentials to reproduce a new run. Repetitions may differ.
