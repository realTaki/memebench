# ZeroShot: Pi × GPT-6 Luna Medium (native v5)

**Result:** 200/200 completed Boolean decisions, 103 follow and 97 explicit skip. Realized P&L **+$26.90** on $235.88 gross buy capital (11.40% ROI). This is a completed native-direct v5 group, not the historical relay or V9 protocol, and no live orders were placed.

| Metric | Current Pi (native direct v5) | Historical Pi (Harbor relay) | Historical Pi (V9) | All-follow reference |
|---|---:|---:|---:|---:|
| Scored cases | 200 | 200 | 200 | 200 |
| Followed | 103 (51.5%) | 104 (52.0%) | 4 (2.0%) | 200 (100%) |
| Gross capital | $235.880933 | $220.498840 | $6.661739 | $402.458056 |
| Realized P&L | +$26.897877 | +$3.353444 | +$0.311848 | +$29.171245 |
| ROI | 11.4032% | 1.5208% | 4.6812% | 7.2483% |
| Agent phase / task (s) | 19.5343 | 32.59 | 17.25¹ | — |
| Input / output tokens | 6,636,131 / 64,530 | 17,563,007 / 285,784 | 11,786,503 / 87,215 | — |
| Cached input | 4,537,766 | 13,165,223 | 1,382,784 | — |
| Cache hit (weighted) | 68.3797% | 74.96% | 11.73% | — |
| API-equivalent selected base cost | $0.28747916 | $0.71432263 | $1.09780724 | $0 |

¹ V9 reports accepted decision latency, not the exact current native Agent phase. The historical [Harbor relay](native-local-luna-medium-seed42-200.md) and [V9 report](pi-agent-session+GPT-6-Luna-Medium/v9-paper-seed42-200/report.md) used earlier task and evidence interfaces. The new run uses realized P&L directly rather than the historical profit-sign objective. Results are descriptive across changed conditions, not an isolated prompt, transport or harness effect. Different peer-lane activity and provider/cache state may affect duration. The [all-follow reference](all-follow-paper-seed42-200.md) is deterministic on the same ordered 200-case roster, not a ranked model.

## Paired replay versus the earlier relay run

All 200 original sample IDs in both private ledgers matched in the same order. Independent replay of the canonical rows matched both reported aggregates and the deterministic reference. The following values use the same if-follow economics, not a new run:

| Decision pattern | Cases | Gross capital if followed | Realized P&L if followed |
|---|---:|---:|---:|
| Both follow | 76 | $170.527455 | +$8.108544 |
| Both skip | 69 | $116.605738 | +$7.028467 |
| Current follows only | 27 | $65.353478 | +$18.789333 |
| Earlier relay follows only | 28 | $49.971385 | −$4.755099 |

Current P&L exceeds the earlier relay by $23.544433; both the new follow choices and the earlier-only losses avoided contribute. Compared with all-follow, current P&L is $2.273368 lower while committing $166.577123 less capital. This is a realized-paper-P&L comparison, not a claim of real investment suitability or causation.

## Execution, metering, and recovery

Native Pi SDK 1.8.0, subscription OAuth/direct provider, actual returned `gpt-6-luna`, medium effort. One fresh local Harbor Agent per case, 300-second deadline and point-in-time MCP with initial token metadata, seed 42 / 200 paper-sample cases. The Agent phase excludes setup and verifier. Selected 200 accepted native phases total 3,906.855758 s (median 17.3862 s); accepted submission latency averages 19.3431 s. No final timeout/no-answer.

- 727 observed completed native SDK responses with reported usage, 653 with nonzero cache reads; 68.3797% input-token weighted cache and 89.8212% response-cache hit. The meter observes SDK responses, not HTTP status/request count; largest observed single response input is 42,764 tokens. No native compaction start/completion observed in the 200 selected receipts.
- Base API-equivalent cost uses [pinned Luna standard rates](../../tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: 0.1 uncached input, 0.01 cached input, 0.5 output; observed 2026-12-12). Base selected estimate $0.28747916 ($0.00143740/task), not a subscription invoice; no unreported cache-write premium is inferred.
- The original execution preserved 192 completed answers at source `facb651`. At ordinal 193, one native WebSocket provider error interrupted a trial after 13.357917 s, one known terminal receipt (5,761 input / 3,456 cached / 151 output) and one error with no terminal usage report. The latter is unobservable, not zero. Ordinal 194 was canceled before Agent execution. The reviewed host-only recovery correction `8b2ab43` permitted the missing eight answers to run at `86859c7`; all previous sealed answers remained untouched. The recovered selected 200 cases include each ordinal exactly once. Known all-attempt base cost is at least $0.28781972; total observed Agent seconds 3,920.213675, with one canceled attempt lacking a phase duration. No fabricated time or unknown tokens included.

## Observed evidence use

All 200 selected visible sessions were independently matched to explicit accepted Booleans. There were 2,695 matched tool call/result pairs: 2,395 MCP-class calls (including nine `delegate_specialists` calls), 100 native local calls (76 reads, 24 Bash) and 200 submission calls. All 200 cases used MCP; 73 used local tools against query-file paths, with 428 file-return receipts across the run. Seventeen cases used 24 explicit Python-shaped Bash calls (20 reported exit 0, one nonzero, three unknown); 18 queried OHLCV/candlestick tools (19 calls). One non-fatal Bash tool error at ordinal 25 occurred; it did not prevent the selected submitted answer. Longest streak of the same Boolean: seven; longest streak without local tools: ten; no case omitted MCP entirely. Query receipt and local access do not prove the correctness or thoroughness of a model's private strategy. The selected native meter, source checks and accepted ledger are independently verified; raw per-case sessions and query records remain private.

## Reproduction

- [Machine-readable aggregate and evidence hashes](native-direct-pnl-v5-pi-seed42-200.json). Exact cohort SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`; shared/task datasets remain pinned to authorized V1 inputs, even though the shared V2 license documentation was corrected with identical data bytes.
- [Original execution source facb651](https://github.com/realTaki/memebench/commit/facb651d370fa5594aa4d6aa01a8048408cf2613), [reviewed recovery correction 8b2ab43](https://github.com/realTaki/memebench/commit/8b2ab435c90e82b3843e2a3d10ad6d0b3e7706cd), [resumed execution source 86859c7](https://github.com/realTaki/memebench/commit/86859c78a238f5ff1f9a5e56555060999add9f97). Exact v5 prompt, initial signal metadata proof, projection and all selected source/configuration lineage validated by the formal analyzer. Batch SHA-256 `1b59dc81b6e7a0d98e20aacc5186a8c164c735ebb687118f67e930fe9534fe9d`; final combined ledger SHA-256 `246ca783f07dc8b8a4442bd2f785def0f3ad39fe7db9766e4911e036cb657181`.
- The local native environment uses Agent 1 CPU / 6 GiB, shared MCP 2 CPU / 8 GiB; no raw trading records, native prompts, credentials or private per-case decisions are published. Use the [canonical task and runner](../../tasks/copy_trading_zeroshot/README.md) with authorized V1 dataset access.
