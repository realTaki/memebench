# ZeroShot: Codex SDK × GPT-6.1 Terra Medium · 200 cases

**Result:** 200/200 explicit accepted decisions, 111 follows (55.5%), 89 skips. Realized P&L **+$24.30** on $245.55 gross capital (9.90% ROI). No timeout, unanswered signal or replacement.

| Metric | Current Terra Codex | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 111 (55.5%) | 200 (100%) |
| Gross capital | $245.554729 | $402.458056 |
| Realized P&L | +$24.298067 | +$29.171245 |
| ROI | 9.8952% | 7.2483% |

Independent V1 replay matches every evaluator decision. Skips avoided 50 losses ($32.315973), missed 39 winning opportunities ($37.189150), and omitted no flat outcomes. The observed P&L difference against [all-follow](all-follow-paper-seed42-200.md) is −$4.873177 with $156.903327 less gross capital. One historical cohort, not a causal result.

## Native protocol and timing

Native direct Codex SDK, requested `gpt-6.1-terra` Medium, subscription OAuth. One fresh agent per signal, full evidence, shared V1 / task V1, seed 42 paper sample, fixed 300-second case budget. The official native web-search setting was disabled and no search was observed. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB; all 200 resource receipts verified.

| Measure | Actual |
|---|---:|
| Mean Agent time/task | 23.021218 s |
| Total observed Agent time | 4,604.243665 s |
| Mean answered submission latency | 22.734117 s |
| SDK native requested/completed | 200 / 200 |
| Aggregate input / cached input / output | 18,626,606 / 15,391,466 / 78,496 |
| Input-token-weighted cache hit | 82.631618% |
| Reported reasoning component of output | 12,846 |
| Largest SDK-turn aggregate input | 177,706 |
| Base API-equivalent estimate total | $4.3971933 |
| Base API-equivalent task cost | 2.198597¢ |

Pinned Terra rates (USD per million uncached input $1, cached input $0.05, output $5) provide a base API-equivalent estimate, not a subscription bill. The SDK exposes whole-turn token aggregates, not individual HTTP requests, returned provider identity, individual request lengths, cache-write TTL or any unobserved provider-side fees. No native SDK failure/interruption or incomplete turn was observed. Native compaction events are not exposed by the SDK; no zero-count inference is made.

## Observed evidence

All 200 explicit submissions match the evaluator and native inference receipts. 1,664 completed MCP calls across all 200 signals, no unmatched MCP dispatches; 584 query-file receipts across all 200. The Agent made 132 observed local commands across 107 signals with matched outcomes (129 exit zero, three exit one); 62 signals had Python calls, 53 used OHLCV/K-line. Every signal had MCP activity. These describe observed behavior, not the cause of performance.

## Reproduction

- Job `copy_trading_zeroshot-51c42154d626`; [actual pinned source 226762b](https://github.com/realTaki/memebench/tree/226762b06e2a9039e7a73d0490655961f7c391f1); [formal analyzer](https://github.com/realTaki/memebench/blob/bd37b499f29015babd90eaf57b114946c9efb228/experiments/native_score.py).
- Batch SHA-256 `5ce845ca8eea269364792857a7d1132adb217a2b1bae39dac2c5fd2a517848a5`; ledger `214e372652a274cd66e5e41f2b0da58aac30382c03f913a0d0fa9a0581d66420`; roster `722b09919c71094cfe51b2bfbdec35f022cca6359d2aeca3f796d374df6da9ed`; plan `c4b7d4c158bbfa1a46d1e33b3d7a8952d37f2b12d65c12d23412c9c1a7b8b78c`; aggregate `929198b22d537a47a1187d7125ab3094f14718b80015aa009061de3a658de502`; server admission `8ed3a8933766fc572a5b9a0a22e225043509c0932dcdec722f5ebcca151a9616`; resource receipt `e5d74aee7f43fc2e722a452b938d1545764d0fbf0bec37d142f56689ac8e9d6e`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v5-terra-codex-seed42-200.json). No raw decisions or private session text released.
