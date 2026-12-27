# Q1 Modeling · no-basic-metadata · Luna Medium / Simple Agent · 500 cases

**Completed 500/500:** one follow (0.2%), realized simulated P&L **+$0.70** on $3.19 gross capital (22.05% ROI). The full-evidence control also followed one, a different signal. High ROI here is based on very little capital. This is a restricted Q1 result, not a new full-evidence leaderboard point.

| Metric | Same-roster full evidence | No basic metadata | All-follow reference |
| --- | ---: | ---: | ---: |
| Scored signals | 500 | 500 | 500 |
| Followed | 1 (0.2%) | 1 (0.2%) | 500 (100%) |
| Gross capital | $4.000000 | $3.191810 | $1,054.716186 |
| Realized P&L | +$0.604676 | +$0.703825 | +$67.332856 |
| ROI | 15.1169% | 22.0510% | 6.3840% |
| Successful structured market/history read coverage | 3/500 (0.6%) | 4/500 (0.8%) | N/A |

Independent exact V2 replay matches the [same-roster full control](../../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md). There were two different decisions (one follow→skip, one skip→follow), no common follow, no follow-rate difference. Paired P&L difference **+$0.099149**, ROI +6.934067 pp, descriptive mint-cluster 95% case-mix P&L interval [−$1.79, +$2.12] (406 clusters, 10,000 paired draws, seed 42), and follow-rate interval [−0.60, +0.60] pp. The apparently constant conditional ROI difference is a consequence of both arms selecting one distinct signal; only 3,985 bootstrap draws invested in both arms. It is not a precise model-level effect. Omitting the largest absolute flip as a post-hoc sensitivity gives −$0.60; omitting both leaves zero investment and zero P&L in both arms, with ROI undefined. The primary result retains all 500. The [same-roster all-follow reference](../../../benchmarks/copy_trading_modeling/all-follow-paper-seed42-500-v2.md) exceeds the restricted P&L by $66.63.

## Actual treatment and observed behavior

All **500 delivered signal payloads** exactly matched the registered `no-basic-metadata` projection of the full-control's respective claims. Creator address, launch block, launch timestamp, launch transaction ID, pool address and URI were removed in every claim. Retained name and symbol, first trade, token/wallet addresses, and signal time/block matched the full control exactly. The intervention also covers the registered direct lifecycle evidence surfaces, but no market-summary call was made in the masked arm; don't extrapolate delivery on unqueried surfaces.

Raw trading history and local computation remained available. The complete trace contained 1,014 matched tool calls/results including 500 current-signal claims, 500 accepted native follow/skip submissions, two fit history attempts (one generic unsupported/unavailable response followed by a successful raw trading query), four live raw trading-history queries, and four successful shell calls (one fit, three live). There are five retained query files (425,592 bytes) and eight work files (5,638 bytes). The same unique successful structured market/history read coverage rule yields 4/500 for the mask (four trading-history cases, zero market), vs full 3/500 (three history, two overlapping market). The final observed raw-history/local-shell investigation was at signal 4, followed, and signals 5–500 were all genuine explicit skips, a 496-case streak. Every ordinal/boolean pair matched the evaluator ledger. No model rationale for the long streak is recorded and the observed provider/evaluator evidence shows no default-on-error behavior.

Separate stochastic runs share the task V2 data, chronological roster, prompt, metadata proof and registered projection source, yet have distinct executable pin and peer exposure. Verified masking is not sufficient to establish a causal treatment effect on choices or P&L; these are descriptive paired results for the realized sessions.

## Execution and metering

Direct native Simple Agent, exact returned `gpt-6-luna` Medium via subscription OAuth. Agent 1 CPU/6 GiB, shared MCP 2 CPU/8 GiB verified. Voluntary fit seal, 1,800 s fit/15,000 s live cap; all 500 accepted progressive time/block boundaries and exact submissions verified. Natural terminal at 01:52:44 UTC, runner exit 0.

| Measurement | Actual |
| --- | ---: |
| Fit | 20.400180 s |
| Live | 2,139.561772 s |
| Fit + live | 2,159.961952 s |
| Mean live/task | 4.279124 s |
| HTTP 200 / exact Luna terminals | 1,015 / 1,015 |
| Reported input / cached input / output | 75,258,256 / 75,114,629 / 19,420 |
| Input-weighted cache hit | 99.809154% |
| Max metered input per request | 140,585 |
| Reference API-equivalent estimated total | $0.77521899 |
| Estimated per-task cost | 0.155044¢ |

No observed 429, missing/incomplete terminal, compaction, timeout or unanswered case. Every measured input stayed below the 272,000-token long-context threshold. Reference Luna rates USD/million uncached $0.10, cached $0.01, output $0.50, not actual subscription billing.

## Reproducibility

- Masked job `copy_trading_modeling-e309e2876a16`; [actual pinned source a441c77](https://github.com/realTaki/memebench/tree/a441c770403bc5b58126b6147aa1bed2931100f8); full control `copy_trading_modeling-d76042410d29` source `52f747c325cb73d234c2e120b9f807f5084f5b70`, batch `03fc31da9228d283bef463bb11cbbfd366614941804ce0ab583e9d368591e1d7`; shared MCP source `6b7cb547514a2ead5521666b68c0c3862dfefef0`.
- Batch SHA-256 `9710df3b429ec7f77e70cda0a6f65de63e6f61b94fd0cfed2b9b1309aa49f461`; plan `ed4eee1816b12c94e47d5737d3562a0badb11112004e90e5570dfa293271a27c`; evaluator `2c1f79d27011ba50b86f48922b55afbe59448f9b8c73fe97f573056a8f3d0b6b`; ledger `da5cac727060d339e9bab10c233ae0ca573595b049b07eeba8fbd4a3ffe0d038`; accepted times `abe2e4bdfcc20fb935560f4c7c75b914bf89217df40ba575a2651de2e1ab155b`; roster `591a1e95865357c59902925da7e8eae106bf99cf42ce5eec7b54a797a8de44a4`; admission `705d90d2e22d0e79eef7fd421c54020b82f2de42328cb4ffded342e2ad3da7fc`; resources `fffafa3cd4f864d5945fe30d293283587d76046a9ed56016cb531ab3e5bf07b4`.
- [Canonical analyzer](https://github.com/realTaki/memebench/blob/2825e9a03f61038e7164b24d5becc07f3aedc5e1/experiments/native_score.py); [machine-readable aggregate](native-modeling-v6-result-n500.json). All 11 artifacts and full-control receipt hashes verified; original session traces remain private. No raw decision rows or private identifiers released.
