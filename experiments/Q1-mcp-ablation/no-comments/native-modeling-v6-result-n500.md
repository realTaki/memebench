# Q1 Modeling · no-comments · Luna Medium / Simple Agent · 500 cases

**Completed 500/500:** 235 follows (47.0%), **+$20.47** realized simulated P&L and 4.03% ROI on $508.21 gross capital. The full-evidence control followed one. This is a restricted-evidence Q1 arm, not a full-evidence leaderboard point.

| Metric | Same-roster full evidence | No comments | All-follow reference |
| --- | ---: | ---: | ---: |
| Scored signals | 500 | 500 | 500 |
| Followed | 1 (0.2%) | 235 (47.0%) | 500 (100%) |
| Gross capital | $4.000000 | $508.205495 | $1,054.716186 |
| Realized P&L | +$0.604676 | +$20.466684 | +$67.332856 |
| ROI | 15.1169% | 4.0272% | 6.3840% |
| Successful structured market/history read coverage | 3/500 (0.6%) | 500/500 (100%) | N/A |
| Comment-specific evidence requested or returned | 0 | 0 | N/A |

Independent exact V2 replay matched the [same-roster full control](../../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md) and all 500 accepted decisions. The two arms changed 236 decisions (one follow→skip, 235 skip→follow), follow rate +46.8 percentage points; no common follow. Paired P&L difference **+$19.862008**, and ROI difference −11.089644 pp. The 95% descriptive mint-cluster case-mix P&L interval is [−$25.80, +$77.35] (406 clusters, 10,000 paired draws, seed 42). The follow-rate interval is [+42.17, +51.30] pp; ROI [−20.30, +0.68] pp on 6,287 valid draws (not all bootstrap replicates invest in both arms). Omitting the largest absolute flip yields +$5.13; omitting the two largest gives −$1.84 as post-hoc sensitivity. The primary contrast retains all 500. The [all-follow baseline](../../../benchmarks/copy_trading_modeling/all-follow-paper-seed42-500-v2.md) exceeded restricted P&L by $46.87.

## Treatment exposure and actual behavior

**Neither observed run requested or received comment-specific evidence in either phase.** The mask makes reply history unavailable, but the full control never requested it either. Both traces had zero comment-specific tool calls/returns, zero live ordinals with such an observation, and zero comment-specific literal mentions in local shell arguments. No Modeling retrospective comment-bot totals were used. All 500 observed initial signals in both arms matched exactly, and the two market-summary responses obtained by both arms matched. These facts do not imply anything about unqueried data or hidden reasoning.

The overall permitted evidence-use behavior was markedly different. Using a consistent denominator of unique live signals with a successful structured market/history response, fit excluded, the full control read 3/500 (two market-summary and three trading-history cases), whereas the restricted arm read 500/500 (500 market and 500 trading-history cases). The mask's actual 2,012 matched tool calls/results included three fit history calls, 500 live trading-history, 500 market summaries, one OHLCV, two local shell, 500 current-signal claims and 500 explicit accepted submissions; all 500 native boolean/ordinal pairs match the evaluator exactly. The full trace had 1,017 matched calls/results. There are 503 retained query files (30,420,176 bytes), six local work files (2,601,984 bytes), and no retained session-file attachments. The fit and live phase traces are available privately for reproducibility.

Because the two arms never consumed comments, **the observed score gap cannot be attributed directly to removal of consumed comments**. They are separate stochastic runs using the same chronological roster, prompt, proof, and requested native model/harness, but different executable source/peer exposure. The large difference in investigation behavior is an observed outcome of these sessions, not a demonstrated causal mechanism. The paired interval represents case-mix uncertainty, not repeat-run variation; no pooled five-arm or causal claim is made.

## Execution and metering

Direct native Simple Agent, exact returned `gpt-6-luna` Medium via subscription OAuth. Agent 1 CPU/6 GiB, MCP 2 CPU/8 GiB verified, fit cap 1,800 s, live cap 15,000 s. Voluntary fit seal; all 500 legal progressive time/block boundaries verified. Native Harbor completed naturally at 00:28:43 UTC with exit 0.

| Measurement | Actual |
| --- | ---: |
| Fit | 13.602348 s |
| Live | 6,770.039509 s |
| Fit + live | 6,783.641857 s |
| Live/task | 13.540079 s |
| HTTP 200 / exact Luna terminal responses | 1,511 / 1,511 |
| Input / cached input / output | 189,795,789 / 188,817,181 / 71,547 |
| Input-weighted cache hit | 99.484389% |
| Max metered input per request | 253,189 |
| Reference API-equivalent estimated total | $2.02180611 |
| Estimated per-task cost | 0.404361¢ |

Two native context-compaction summaries completed (492,788 input / 940 output tokens, 25.624 s, resumed input 5,655 then 8,294), included in metered totals. All measured inputs stayed below the 272,000-token long-context threshold. No missing or incomplete native terminal, observed 429, timeout or unanswered case. Pinned reference Luna rates USD/million uncached $0.10, cached $0.01, output $0.50; not actual subscription billing.

## Reproducibility

- Masked job `copy_trading_modeling-47047c5f95a5`; [actual pinned source 232748a](https://github.com/realTaki/memebench/tree/232748a395518fdd2b766c80b05817a1cb6e843b); control job `copy_trading_modeling-d76042410d29` source `52f747c325cb73d234c2e120b9f807f5084f5b70`, batch `03fc31da9228d283bef463bb11cbbfd366614941804ce0ab583e9d368591e1d7`. Shared MCP source `6b7cb547514a2ead5521666b68c0c3862dfefef0`. All 11 mask artifact hashes and control source receipts independently checked.
- Batch SHA-256 `5b8a92b113f8f4ab1820a504940d9659f8204000c3befcbc0132ebc62b332c06`; plan `82b3c045c2adb4ed3d83948386512af7cda40f1f310eac65359498641b05ed4c`; evaluator `17b30e4142d14f35ad1fb53d4ff4c0195cc2b736a1fcaec2c060beb86f661f27`; ledger `7527d04534e38ef5fc385aee07821ccb9a6f66531fe39783e68cd8f4a428512f`; accepted times `2c90088ede85391a12399670c5a4e75ebe19a46ca924c9fec32616c4057043ed`; roster `2cfbcb653080fc8836bc05931ed7e4ef65ed2d47663ebb084b6615a482eb18f6`; admission `c3991180a170e1fb9adff8d7f33cc32918c42fde6c46a87f68d56bf690006083`; resources `635f9129c74fc483a9cad19b071039a75559eeb7ca1492a47139ec4351d53043`.
- [Canonical analyzer](https://github.com/realTaki/memebench/blob/09ad168001c54671adc0709fbe27c2ec95b4936d/experiments/native_score.py), [machine-readable aggregate](native-modeling-v6-result-n500.json). This is the untrimmed, full 500-case Q1 contrast; it does not enter mainline sensitivity or ranking. No raw decision rows or private session text released.
