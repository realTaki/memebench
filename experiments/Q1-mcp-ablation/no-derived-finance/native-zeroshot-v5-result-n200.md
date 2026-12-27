# Q1 · ZeroShot 200: hide derived financial evidence

**Result:** 200/200 scored cases in both conditions. No derived finance followed 13 (6.5%) and realized **+$4.30** on $14.20 gross capital (30.30% ROI). The full control followed 81 (40.5%) and realized −$4.96. One genuine 300-second timeout in the restricted arm scored zero; it is not an explicit skip. This is a restricted-evidence Q1 arm, not a full-evidence leaderboard point.

| Metric | Full evidence | No derived finance | Difference |
| --- | ---: | ---: | ---: |
| Scored cases | 200 | 200 | 0 |
| Answered / timeout | 200 / 0 | 199 / 1 | |
| Followed | 81 (40.5%) | 13 (6.5%) | −68 (−34.0 pp) |
| Gross capital | $171.910695 | $14.197014 | −$157.713681 |
| P&L | −$4.958250 | +$4.302312 | +$9.260562 |
| ROI | −2.8842% | +30.3043% | +33.1885 pp |
| Structured market/history read coverage | 200/200 (100%) | 200/200 (100%) | 0 pp |

Independent V1 replay matches all 200 selected results and the [current full control](../../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-luna-simple-seed42-200.md), seed 42, same ordered cohort, frozen prompt and projection source. The [all-follow reference](../../../benchmarks/copy_trading_zeroshot/all-follow-paper-seed42-200.md) realized +$29.171245 on $402.458056 capital (7.2483% ROI), exceeding the restricted arm P&L by $24.868933. This arm does not enter the mainline ranking or sensitivity view.

## Paired comparison

Score-level decisions changed in 84 cases: 76 full follows became no-copy (75 explicit skips, one genuine timeout), eight skips became follows. Five were common follows and 111 common no-copy cases. Mint-cluster resampling (183 mints, 10,000 paired draws, seed 42) gives unadjusted descriptive 95% case-mix intervals for mask minus full:

- Follow rate −34.0 pp [−41.91, −26.11].
- Realized P&L +$9.26 [−$10.47, +$29.88].
- ROI +33.19 pp [−10.08, +79.07].

With only the 199 cases answered in both arms, the descriptive P&L contrast is +$8.86. Removing the two largest absolute flip contributions as a separate post-hoc sensitivity leaves +$6.93; the primary endpoint retains all 200. The high restricted ROI uses little capital. The case-mix interval crosses zero for P&L, and it does not measure repeat-run uncertainty. Different executable/host recovery and peer exposure, plus one run per condition, prevent causal attribution to hidden finance alone.

## Verified treatment and observed tool use

All 200 actual initial parent observations matched across the two arms. The evaluator withheld derived wallet summaries and charts, while retaining initial transaction facts, lifecycle fields and legal raw transaction/history tools. The selected actual session logs contained 4,260 matched tool calls/results (full 3,149).

| Restricted tool result | Verified fixed unavailable returns |
| --- | ---: |
| Wallet rolling returns | 292 |
| Wallet closed projects | 289 |
| Wallet open positions | 201 |
| Token OHLCV | 46 |
| Token candlestick charts | 20 |
| Total | **848** |

Every one of these returns matched the exact fixed unavailable receipt, not zero or a fake page. Across all 280 market-summary and 282 entry-context returns, the observed retained field sets were limited to the registered lifecycle/entry facts (launch time/block, graduation status, age, token address and entry amount/price as applicable). Raw token/wallet history and local computation were still available: 186 token-history returns, 310 wallet-history and 295 local-shell calls. Successful structured market/history coverage was 200/200 in both arms (full: 200 market, 94 wallet/token history; mask: 200 market including partial lifecycle summaries, 165 wallet/token history). This includes the scored timeout's delivered evidence but not an invented answer. Tool delivery does not prove consumption or hidden reasoning.

## Native execution and exact recovery lineage

One fresh native Simple Agent per independent case, direct subscription OAuth, returned `gpt-6-luna` Medium, 300-second Agent limit. The final selected sequence is 20 original accepted cases from `cb310401e678`, 88 from `f359a2ed98b6` and 92 from `b601aa797e8e`. Original infrastructure read failures in attempts for #21 and #109 were reviewed and invalidated before scoring, after two completed provider turns each. Later selected decisions begin at the corresponding ordinal; there is no duplicated scored answer or pooling of an older condition. The two reviewed host-only source transitions preserve the same actual participant image, registered projection, prompt, official roster and evaluator image; the latter continuation recreated the read-only MCP service following the reviewed retired evaluator boundary. Original stopped records remain intact. The native analyzer and exact V1 replay accepted all selected evidence.

In #185, the actual Agent phase reached its ordinary 300-second cap (recorded observer 300.095461 s), with the last HTTP200 stream lacking its terminal event. The evaluator recorded unanswered and the scorer assigned no-copy/zero. It did not emit a genuine false submission. Six completed provider turns from that timed-out trial are metered, one terminal's usage is unknown. No more specific reason for the missing terminal is established, and the normal cap case is not invalidated or rerun. No OOM/kill was observed in the near-terminal shared MCP snapshot; resource telemetry cannot establish the cause of this particular request.

| Measurement | Actual |
| --- | ---: |
| Selected Agent phase total (200 scored) | 8,520.423152 s |
| Mean Agent phase/task | 42.602116 s |
| Median Agent phase/task | 35.375938 s |
| Answered-only mean Agent phase (199) | 41.308179 s |
| Selected native HTTP200 / terminal responses | 1,459 / 1,458 |
| Selected reported input / cached / output | 9,594,919 / 7,570,326 / 157,882 |
| Selected reported cache hit | 78.899322% |
| Max individually metered selected input | 17,901 |
| Reference API-equivalent selected reported cost | $0.35710356 |
| Reported cost/scored task | 0.178552¢ |

Two invalidated infrastructure attempts together used four exact Luna terminals: 23,180 input / 13,200 cached / 535 output and $0.00139750 measured cost. Across 200 selected + two invalidated + two other canceled attempt records, known metered reference cost $0.35850106, excluding missing terminal usage. Observed durations 202/204 records (8,546.217038 s); missing durations are not fabricated. All recorded HTTP statuses 200; no observed 429 or incomplete completed terminal. All measured inputs below 272,000; no recorded context compaction. Pinned reference rates USD/million uncached $0.10, cached $0.01, output $0.50; not actual subscription billing.

## Reproducibility

- Actual selected execution sources [2a1f7e2](https://github.com/realTaki/memebench/tree/2a1f7e2dbcb6d1acd87c17a9af54f06fe1287245), [ace3ce3](https://github.com/realTaki/memebench/tree/ace3ce36344840cd84742e345d0f71faef2afd84), [e977953](https://github.com/realTaki/memebench/tree/e977953503c9d17cc44e9687f264bea4da5a0a1c); same participant image SHA256 prefix `f6b2acef`. Full control `1fcb0861fbd8` source `714d1dd13171b8838b6dcd9f224b034b55412979`, batch `6c06b36729ffb40cf1e1d900f961dd2d5003be483754093fcaea58ae60a15b62`.
- Final job `copy_trading_zeroshot-b601aa797e8e`, batch SHA256 `cb4c700e031b6795dacfed59cd8f0c7b56e4d4ca82242db620ecfe2c52665611`, ledger `26afe09c17a430b14179eb8e1469896ebfa4920cbf7eb3f818e8c0d0de1844f7`, plan `2561e2b61e007cdd033a33fba9b0743837af7ba93afdff40dc16ac556641dda0`, aggregate `39747672fd9edc2cc355ac509221458041baf5ed1437070a5ab8c6ffa5606d76`, roster `264412a4e5b69ac46b1ed5ba71e01c3c3ac7322402bc11ec9bcad83678ab3073`, admission `b9e9ef7116b915de8e2b557072bfde93f24f0196d3fd3b4e187ce9933fd9ccf5`, reviewed transport admission `42734d4efc605520349400c0dd41433bda49e80156f6353859619c66e3e46fa7`, resources `2afd852ba738cb6561fbe3d894c7fea2346cc3d180a3d175ea380a6ec4d7755d`.
- [Machine-readable aggregate](native-zeroshot-v5-result-n200.json); [canonical analyzer](https://github.com/realTaki/memebench/blob/34eea7d4eb814614f810d4eb01ea405e330903d0/experiments/native_score.py). All ten final artifact hashes, exact selected replay and both sets of observed session returns verified independently. No raw decisions, content, private case identifiers or logs released.
