# ZeroShot: Pi × GPT-6 Luna Medium (native v5)

**Result:** 200/200 completed Boolean decisions, 103 follow and 97 explicit skip. Realized P&L **+$26.90** on $235.88 gross buy capital (11.40% ROI). This is a completed native-direct v5 group; no live orders were placed.

| Metric | Current Pi (native direct v5) | All-follow reference |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 103 (51.5%) | 200 (100%) |
| Gross capital | $235.880933 | $402.458056 |
| Realized P&L | +$26.897877 | +$29.171245 |
| ROI | 11.4032% | 7.2483% |
| Agent phase / task (s) | 19.5343 | — |
| Input / output tokens | 6,636,131 / 64,530 | — |
| Cached input | 4,537,766 | — |
| Cache hit (weighted) | 68.3797% | — |
| API-equivalent selected base cost | $0.28747916 | $0 |

Compared with the [same-roster all-follow reference](all-follow-paper-seed42-200.md), current P&L is $2.273368 lower while committing $166.577123 less capital. The baseline is deterministic, not a ranked model.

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
