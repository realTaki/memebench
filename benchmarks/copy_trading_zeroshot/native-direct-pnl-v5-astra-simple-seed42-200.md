# ZeroShot: Simple Agent × GPT-6.3 Astra Medium (native v5)

**Result:** 200/200 completed Boolean decisions, 87 follow (43.5%) and 113 explicit skip. Realized P&L **+$24.91** on $205.52 gross buy capital (12.12% ROI). This is the completed native-direct v5 group, distinct from earlier protocols; no live orders were placed.

| Metric | Current Astra Simple | Same-roster all-follow reference |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 87 (43.5%) | 200 (100%) |
| Gross capital | $205.522857 | $402.458056 |
| Realized P&L | +$24.907556 | +$29.171245 |
| ROI | 12.1191% | 7.2483% |

Independent replay matched the native score and the [deterministic all-follow reference](all-follow-paper-seed42-200.md) on the same ordered 200-case roster. Of 113 skipped signals, 45 would have been profitable and 68 losing; skips avoided $37.696851 in losses and missed $41.960541 in gains. P&L was $4.263689 lower than all-follow, using $196.935199 less capital. These are historical deterministic counterfactuals, not expected future returns.

## Execution, metering, and recovery

Native Simple Agent, subscription OAuth/direct provider, requested and provider-returned exact `gpt-6.3-astra`, Medium. One fresh Harbor Agent per case, 300-second deadline and point-in-time MCP with initial token metadata, seed 42 / 200 paper-sample cases; full evidence. Agent 1 CPU/6 GiB and shared MCP 2 CPUs/8 GiB verified for all 200 selected native trial receipts, swap zero. The original stopped job had only 64/200 planned resource receipts and a false whole-job completion flag; these 64 and all 136 resumed trial limits match exactly. Another lane shares the MCP container, so elapsed timings are not isolated-host evidence.

| Measurement | Value |
|---|---:|
| Selected native Agent phase total | 8855.684 s |
| Mean Agent phase per task | 44.278 s |
| Median Agent phase per task | 40.941 s |
| Mean accepted-submission latency | 44.085 s |
| Native terminal responses | 1,015 |
| Input / cached input / output tokens | 8,936,787 / 5,740,660 / 126,775 |
| Input-token-weighted cache hit | 64.2363% |
| Maximum metered input per request | 20,199 tokens |
| Base API-equivalent estimated total | $32.93628 |
| Base API-equivalent estimated cost/task | 16.46814¢ |

The estimate uses [pinned Astra standard API reference rates](https://github.com/realTaki/memebench/blob/e8fa1e20119750f98a80fda40f3963e7bffcf8f8/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 8.00, cached input 0.40, output 40.00; observed 2026-12-12). All observed requests are below the 272,000-input-token long-context threshold. Rejected-request token usage and cache-write TTL are unobserved; this is a base equivalent, not a tariff charge or subscription invoice. Native Simple context-event monitoring reported no recorded completed/failed compaction events over the 200 selected meter files.

The original execution at `2f98d22` preserved accepted ordinals 1–64, including #64's recovered HTTP 429. Its orchestrator stopped after that accepted signal; #65 was canceled before native Agent start and had no provider meter. The reviewed host-only change [e8fa1e2](https://github.com/realTaki/memebench/commit/e8fa1e20119750f98a80fda40f3963e7bffcf8f8) permits proceeding after verified recovery, without changing the native task, prompt, adapter, profile or prior answers. The resumed run selected only missing ordinals 65–200. All 200 selected cases therefore appear exactly once, and the earlier zero-accepted diagnostics are not mixed into this complete score.

Of 1,031 actual metered HTTP observations, 1,015 were successful and 16 were HTTP 429 across 14 selected signals; each 429 had a later completed native response within the same accepted trial. Recovery elapsed time is included in the accepted native Agent durations. There was no final timeout or no-answer. The canonical all-attempt receipt separately identifies the canceled #65 as its one missing-duration/no-meter attempt; no invented time or usage is added.

## Observed evidence use

Every one of the 200 selected native inference Booleans and evaluator receipts exactly matches the accepted ledger. All 200 signals used MCP (1,793 completed tool calls), 184 received query artifacts (803 receipts), 56 used candlestick/OHLCV tools (57 calls). There were 363 matched local shell calls across 180 signals: 353 exited zero and ten exited nonzero; none prevented final completion. The retained command shapes show Python in 351 calls and file-reading operations in 179 distinct signals, each also with a query-artifact receipt. Literal shell command bodies and paths are hashed/sanitized in the native trace, so an exact local query-path linkage is unobserved rather than inferred. The longest same-decision streak is six and the longest no-local-tool streak is two; no signal omitted MCP. These observations establish actual interface use, not the correctness or private reasoning of the Agent's strategy.

## Reproduction and experiment reuse

- Original job `copy_trading_zeroshot-9ddcb290cecf`, [source 2f98d22](https://github.com/realTaki/memebench/tree/2f98d22a4488d1af0f26d61c659ff6701820d66c), resumed job `copy_trading_zeroshot-f930d1b754c5`, [source e8fa1e2](https://github.com/realTaki/memebench/tree/e8fa1e20119750f98a80fda40f3963e7bffcf8f8), shared MCP source [74a4816](https://github.com/realTaki/memebench/tree/74a481614d74e71625f098016a2d5f6afc7e121b).
- Exact cohort SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`; final batch SHA-256 `1f2c4439bfe10998b4e09fb0857de41a8eafd4a0bf6115b7203233154e59f0b2`; combined ledger SHA-256 `c1157ad224f6205ccbfb75cbe19e377e9f400fc0878db9cd3828235ca566c84f`.
- [Machine-readable aggregate and evidence hashes](native-direct-pnl-v5-astra-simple-seed42-200.json). The [formal analyzer](../../experiments/native_score.py) and independent replay verify the complete lineage, prompt, full projection, exact source/configuration, actual returned model and all 200 accepted decisions. Authorized dataset inputs remain pinned to V1.
- This same exact native full-evidence Simple Astra run is the [Q3](../../experiments/Q3-model-comparison/README.md) ZeroShot Astra arm. Reuse the existing result rather than duplicating inference. A matched three-model comparison requires all three completed arms.
- No raw trading records, private per-case decisions or sessions are published. Use the [canonical task and runner](../../tasks/copy_trading_zeroshot/README.md) with authorized V1 access.
