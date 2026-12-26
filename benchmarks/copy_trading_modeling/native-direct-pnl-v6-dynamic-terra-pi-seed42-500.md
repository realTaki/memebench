# Modeling: Pi × GPT-6.1 Terra Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 366 follows (73.2%), 134 skips. Realized P&L **+$79.87** on $807.85 gross capital (9.89% ROI). No timeout or unanswered signal.

| Metric | Current Terra Pi | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 366 (73.2%) | 500 (100%) |
| Gross capital | $807.846996 | $1,054.716186 |
| Realized P&L | +$79.865505 | +$67.332856 |
| ROI | 9.8862% | 6.3840% |

Independent task V2 replay matches all 500 evaluator decisions. Skipping avoided 81 losing signals ($58.599820), missed 52 winning signals ($46.067171), and omitted one flat outcome. Compared with the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md), P&L was +$12.532649 on $246.869190 less gross capital. This is one historical cohort, not evidence of causal superiority or future profitability.

## Native execution, timing and cost

One persistent native Pi Agent, direct subscription OAuth, exact returned `gpt-6.1-terra` Medium. Full evidence; shared dataset V1 / task V2, seed 42 chronological 500; fit cap 1,800 s, shared live cap 15,000 s. Progressive point-in-time history and keyset pagination; all 500 accepted time/block boundaries verified. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB, resource receipt true.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 19.915823 s |
| Live phase | 14,511.417903 s |
| Mean live time/task | 29.022836 s |
| Fit + live | 14,531.333726 s |
| Fit + live/task | 29.062667 s |
| Returned Terra response terminals | 2,014 |
| Input / cached input / output | 472,327,302 / 471,861,288 / 73,651 |
| Input-weighted cache hit | 99.901337% |
| Max individually metered input | 463,136 |
| Measured-input long-context responses | 842 |
| Reference API-equivalent estimated total | $40.16246985 |
| Estimated task cost | 8.032494¢ |

The live phase completed 488.582097 s before its shared deadline. Pinned Terra reference rates (USD/million uncached $1, cached $0.05, output $5) yield $24.4273334 at short rates, plus $15.73513645 for observed long-context inputs above 272,000 tokens (2× input, 1.5× output). The estimate includes observed terminal input/output for fit and live, not actual subscription billing. The native meter also recorded 14 provider errors labelled `other`; their HTTP status and usage are unavailable, so no rejected-attempt cost is invented. No missing terminal usage or incomplete scored result. Native compaction events are not exposed, not a measured zero.

## Observed session behavior

The native trace contains 2,003 matched tool calls/results; one history query during fitting and 497 in live. All 500 current-signal claims, 500 shell calls (all exit zero), and 500 explicit follow submissions are observed. The submitted booleans and ordinals match the trusted ledger exactly. No tool-result errors were recorded. There are 498 retained query Parquet files (73,027,835 bytes) and one local work file (729 bytes). Longest identical decision streak was 15 consecutive follows. Maximum recorded history-query wall time was 113.346 s and shell time 1.783 s. These are observed behavior and latency, not proof of a causal effect on the returns.

## Reproduction

- Job `copy_trading_modeling-91e2d6dcda87`; [actual pinned source b200fd3](https://github.com/realTaki/memebench/tree/b200fd3bebe7cc63f5805db779fe17617290231d); [formal analyzer](https://github.com/realTaki/memebench/blob/8b6384269c22522658b608821fd5c296e2dede70/experiments/native_score.py).
- Batch SHA-256 `f4c11b6b904b8cd274d4598c00497eba8f7e61e175f761278db91dd9675c81c4`; plan `c95f80197615e1e3cbc6154f7899c490b326e201c18192e0c90947bd6659f829`; evaluator `2ce1a69b84fc8bcf784ecfc3645fa421191be493cf661ba3ed415d45794612d8`; ledger `903a1f584e4edcf829b168dccd09afa39dca409f9b6175244f30409abf6c086c`; accepted-time receipt `35e8505c41a669f57ac9047d1ba261737b3b4b4e6af6e184938659a6b38f19af`; server roster `a4828bc7f47ec7be5ac5876281e7767ae19ee0e8ebc5d753e2a2dacd2063c7b9`; admission `df68cc7eacb7e7fab6be23440a230e3c49d9bb599a4fdfb7014b80b81549320e`; resources `5799d1df834144a9b52eec508d8a13ac6e6288d181694b31948ec84b23dd7800`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v6-dynamic-terra-pi-seed42-500.json). Matching [old 200-case report](native-direct-pnl-v6-dynamic-terra-pi-seed42-200.md) remains archived. No raw decisions or private session text released.
