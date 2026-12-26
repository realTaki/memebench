# Q1 Modeling · no-name-symbol · Luna Medium / Simple Agent · 500 cases

**Completed 500/500:** 100 follows (20.0%), **+$21.24** realized simulated P&L, 6.59% ROI on $322.40 gross capital. This is a restricted-evidence Q1 arm, not a mainline leaderboard point.

| Metric | Same-roster full evidence | No-name-symbol | All-follow reference |
| --- | ---: | ---: | ---: |
| Scored signals | 500 | 500 | 500 |
| Followed | 1 (0.2%) | 100 (20.0%) | 500 (100%) |
| Gross capital | $4.000000 | $322.400116 | $1,054.716186 |
| P&L | +$0.604676 | +$21.237077 | +$67.332856 |
| ROI | 15.1169% | 6.5872% | 6.3840% |

The [same-roster full control](../../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md) followed one signal, which the masked arm skipped. The masked arm followed 100 signals the full control skipped, for 101 changed decisions (20.2% of cases) and a net follow-rate difference of +19.8 percentage points. No common follow. Exact paired P&L contrast **+$20.632402**; a 95% mint-cluster case-mix interval is [−$15.91, +$60.64] (406 clusters, 10,000 paired draws). Omitting the two largest absolute flip contributions yields +$1.978001 as a post-hoc sensitivity; the primary result retains all 500. Relative to the [same-roster all-follow baseline](../../../benchmarks/copy_trading_modeling/all-follow-paper-seed42-500-v2.md), masked P&L was $46.095779 lower, avoiding $115.074772 of losses while missing $161.170550 of gains.

One complete run per condition, same chronological roster, prompt and dataset/proof, identical requested model and native harness, differing executable sources and peer exposure. The paired interval represents case-mix uncertainty, not model-repeat variability. These are descriptive results, not evidence that hiding names caused the decision change or of a causal model/strategy ranking. The other three masks await completion.

## Actual treatment and observed behavior

The canonical analyzer verified the exact source and evaluator receipts, registered `no-name-symbol` projection SHA `b46cc649edc8e5d21759d9ed5b026533d7d751c0a443152a16cecd1ac634d0c9`, ordered 500 signal identities and all accepted time/block boundaries.

- Every one of 500 observed initial signals had explicit null name/symbol. All other delivered fields matched the full-evidence control exactly (including first-trade, time/block, token/wallet addresses, and launch metadata). Other fields can provide indirect identity cues.
- Two signals had observed market-summary calls in both arms; both returned the same data after excluding name/symbol fields. This does not prove equality for unqueried data. Current implementation's projection applies to the registered evidence surfaces.
- The visible trace contains 1,975 matched tool calls/results: two history calls in fit, 480 history + 480 market summaries in live, three local shell calls (all exit zero), and 500 current-signal + 500 explicit submit calls. The matching native booleans and ordinals agree with the durable ledger exactly. One history reply was unstructured text; no final timeout, no-answer or provider fault. There are 481 retained query files (4,015,783 bytes), eight local work files (2,806,248 bytes), and no retained session-file attachments.
- The full control had only three live signals with extra investigation; the mask had 480/500. This is measured evidence-use behavior, not inferred hidden motive or proof of causal impact.

## Execution and metering

Direct native Simple Agent, exact returned `gpt-6-luna` Medium, subscription OAuth. Agent 1 CPU/6 GiB, MCP 2 CPU/8 GiB verified. Voluntary fit seal, 1,800 s fit and 15,000 s live caps.

| Measurement | Actual |
| --- | ---: |
| Fit | 10.953049 s |
| Live | 4,251.104834 s |
| Fit + live | 4,262.057883 s |
| Live/task | 8.502210 s |
| HTTP 200 / terminal responses | 1,497 / 1,497 |
| Input / cached input / output tokens | 185,652,301 / 184,233,183 / 67,726 |
| Input-weighted cache hit | 99.235604% |
| Maximum measured input per request | 253,377 |
| Reference API-equivalent estimated total | $2.01810663 |
| API-equivalent estimated cost/task | 0.403621¢ |

Pinned Luna rates USD/million uncached $0.10, cached $0.01, output $0.50; every measured input below 272,000 long-context threshold. Two native context-compaction summaries completed, included in the metered totals: summary input 494,557/output 320 tokens, wall time 14.373 s, resumed context input 4,862 then 8,178; no compaction failure or missing terminal. Estimates are not an actual subscription bill.

## Reproducibility

- Masked job `copy_trading_modeling-3fb9f8d9814b`, [actual pinned source 6b7cb54](https://github.com/realTaki/memebench/tree/6b7cb547514a2ead5521666b68c0c3862dfefef0); control job `copy_trading_modeling-d76042410d29`, pinned source `52f747c325cb73d234c2e120b9f807f5084f5b70`, batch SHA `03fc31da9228d283bef463bb11cbbfd366614941804ce0ab583e9d368591e1d7`.
- Batch SHA-256 `3faed8b799d3991eda74ca41d4d2dec25999e526283674ab76c52975121f986c`; plan `c1114bf7f37f60853a75c3f03c3a579058820a12aa771dbd1462779caeaec91d`; evaluator `8a7cd325c61a98034604684949d63d9097bf8fabfe4158784e0aaf158c15ee1c`; ledger `8d1f3072bec12dd9de34ab38f3e12c2491a850b107224c0a7f7fc8aeeed0de3e`; accepted-time receipt `468ed560bd7ebc42d3ccff3ffc05323db9af28ddb0422e74120e69001c3ce3c1`; roster `8b6c201fe74af2f8fbcda7204869e0e6e406cbfe5ca79a97351e2aaae987a52f`; admission `f15e97ac72357e56f774e1fa06e38cb158ff70ffea18e97297033e251e7d44e5`; resources `cea6ff3079ba639aeb1d24630568da123e7c3d8049b6bcfba6aa4cd067b4d54b`.
- [Canonical analyzer](https://github.com/realTaki/memebench/blob/0452f99159b41cfa89d35914f90ac24047c880dc/experiments/native_score.py); [machine-readable aggregate](native-modeling-v6-result-n500.json) including verified condition, session, paired sensitivity and source evidence. Prior [200-case treatment](native-modeling-v6-result.md) remains archived, separate from the current N500 and ZeroShot cohorts. No raw decisions, private session text, or query rows released.
