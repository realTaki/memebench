# Modeling: Pi × GPT-6.2 Sol Medium

**Result:** 200/200 completed decisions, 166 follow (83%) and 34 explicit no-follow, yielding +$36.37 realized P&L and 13.39% ROI on $271.69.

| Metric | Agent | Same-roster all-follow reference |
| --- | ---: | ---: |
| Scored signals | 200 | 200 |
| Followed | 166 (83%) | 200 (100%) |
| Capital | $271.69 | $333.83 |
| Realized P&L | +$36.37 | +$53.49 |
| ROI | +13.39% | +16.02% |

Seed 42, 200 paper-sample signals. The [same-roster all-follow reference](all-follow-paper-seed42-200.json) shares the exact cutoff and ordered identity. Of 34 skipped signals, 17 would have been profitable and 17 losing. Canonical replay shows the skips avoided $6.68 of losses but missed $23.80 of gains: $17.12 less realized P&L than all-follow, with $62.14 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution and resource metering

Native Harbor, one continuous Pi session, direct subscription OAuth, requested and provider-returned exact `gpt-6.2-sol`, Medium. The trusted evaluator verified all 200 chronological signal boundaries, full evidence projection, progressive as-of history with chronological keyset pagination and the initial-token metadata supplement. Fit limit 1,800 s; shared live limit 6,000 s; the Agent sealed fitting voluntarily. MCP 2 CPUs/8 GB and Agent 1 CPU/6 GB were verified. Another benchmark lane shares the MCP container, so timings are not isolated-host evidence.

| Measurement | Value |
| --- | ---: |
| Fit | 1288.086 s |
| Live | 2345.348 s |
| Fit + live | 3633.434 s |
| Live per signal (answer-time metric) | 11.727 s |
| Fit + live per signal | 18.167 s |
| Native Agent phase | 3644.328 s |
| Provider terminal responses (Pi SDK) | 705 |
| Input / cached input / output tokens | 100,448,931 / 100,219,442 / 64,038 |
| Input-token-weighted cache hit | 99.7715% |
| Maximum metered input per request | 227,377 tokens |
| Base API-equivalent estimated total | $11.1213022 |
| Base API-equivalent estimated cost/signal | 5.560651¢ |

The estimate uses [pinned Sol API reference rates](https://github.com/realTaki/memebench/blob/4cca5560af9a05458d678833600e135b99314549/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 2.00, cached input 0.10, output 10.00; observed 2026-12-12). All measured requests are below the 272,000-input-token long-context pricing threshold. Cache-write counters/TTL and any rejected-request usage are not reported; the base estimate is not an exact tariff charge or actual subscription bill. Pi's native SDK terminal meter does not expose HTTP status or rate-limit counts: these are unknown rather than zero.

## Observed behavior

The visible session has 1,423 events and all 708 tool calls matched to results. Fit called the history catalog, 15 history queries, 38 Bash commands, 12 file writes and 12 edits, then voluntarily sealed. Four tool-result errors (three edits and one Bash exit 127) occurred in fit; all 108 live Bash commands exited zero. Live obtained all 200 signals and submitted exactly 200 explicit decisions, all matching the sealed evaluator ledger. It made 113 history queries on 106 distinct signals, 108 Bash calls on those 106 signals and two market-summary calls.

Four retained Joblib files total 6,004,881 bytes. The retained Python predictor contains a Joblib-load call and prediction code. Each of the 108 observed live Bash requests invoked its daemon/client wrapper, exited zero and returned valid JSON containing a prediction Boolean and the matching signal ordinal; two were repeats, so this covers 106 of 200 signals. The first prediction on signal 1 was false, the repeated prediction was true, and the final submission was true. In all, 107 of 108 observed predictions matched the final submitted Boolean; only explicit Agent submissions are scored. The audit did not execute or unpickle the private model.

The longest same-decision streak was 29 explicit follow decisions (#91–119); the longest interval without a recorded extra query or local action was eight signals (#106–113). These are observable decision/tool-use patterns, not explanations of private reasoning. Pi's persisted telemetry did not report per-session compaction counts; absence of a count does not establish zero compaction.

Private retained query artifacts: 128 files, 1,326,902,955 bytes, largest 270,571,192 bytes. Forty-three retained local files total 2,860,856,786 bytes. The longest recorded query wall time was 63.854 s; longest Bash wall time 90.247 s. The raw model, files and session are not reproduced in this report.

## Provenance

- Job `copy_trading_modeling-ceb3303582ba`, execution source [4cca556](https://github.com/realTaki/memebench/tree/4cca5560af9a05458d678833600e135b99314549), MCP source [74a4816](https://github.com/realTaki/memebench/tree/74a481614d74e71625f098016a2d5f6afc7e121b).
- [Formal analyzer ce8829f](https://github.com/realTaki/memebench/blob/ce8829f852ab9689d95ea243f900ebe5a50ab25a/experiments/native_score.py) and independent canonical replay verified source, profile, roster, resources, exact prompt, actual model identity, chronological boundaries, full projection and all 200 accepted decisions.
- Batch SHA-256 `e58c2a5f8932ea0825d83e5e8a004d5ed5a7a7dfd2f1b5b6e64c7ec2b080afd5`. Evidence commitments and aggregate observations are in the [aggregate](native-direct-pnl-v6-dynamic-sol-pi-seed42-200.json). Private per-signal/session/raw data are not published.

Follow the [canonical task and Harbor instructions](README.md) with authorized V1 data and native credentials to reproduce a new run. Repetitions may differ.
