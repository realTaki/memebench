# Modeling: Simple × GPT-6 Luna Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, one follow (0.2%), 499 skips. Realized P&L **+$0.60** on $4.00 gross capital (15.12% ROI). No timeout or unanswered signal.

| Metric | Current Luna Simple | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 1 (0.2%) | 500 (100%) |
| Gross capital | $4.000000 | $1,054.716186 |
| Realized P&L | +$0.604676 | +$67.332856 |
| ROI | 15.1169% | 6.3840% |

Independent task V2 replay matches all 500 evaluator decisions. Skipping avoided 265 losing signals ($156.809458), missed 226 winning signals ($223.537638), and omitted eight flat outcomes. Compared with the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md), P&L was $66.728180 lower on $1,050.716186 less gross capital. The 15.12% ROI is from a single $4 position, not evidence of systematic selectivity or future profitability.

## Native execution, timing and cost

One persistent native Simple Agent, direct subscription OAuth, exact returned `gpt-6-luna` Medium. Full evidence; dataset V1 / task V2, seed 42 chronological 500; fit cap 1,800 s, shared live cap 15,000 s. Progressive point-in-time history, keyset pagination, all 500 accepted time/block boundaries verified. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB, resource receipt true.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 13.127910 s |
| Live phase | 2,162.730475 s |
| Mean live time/task | 4.325461 s |
| Fit + live | 2,175.858385 s |
| Fit + live/task | 4.351717 s |
| Native HTTP 200 / exact Luna response terminals | 1,021 / 1,021 |
| Input / cached input / output | 126,141,016 / 125,895,474 / 19,570 |
| Input-weighted cache hit | 99.805343% |
| Max individually metered input | 242,482 |
| Reference API-equivalent estimated total | $1.29329394 |
| Estimated task cost | 0.258659¢ |

Pinned Luna reference rates (USD/million uncached $0.10, cached $0.01, output $0.50); every individually measured request was below the 272,000 input-token long-context threshold. The estimate covers observed terminal input/output in fit and live, not actual subscription billing. All metered HTTP statuses were 200, with no 429, missing/incomplete terminal or observed Simple compaction event.

## Observed session behavior

The native trace contains 1,017 matched tool calls/results; one history query during fit, three in live, four local shell calls (all exit zero) and two token market summaries. Every one of 500 current-signal responses contained a non-null name, symbol and first-trade object; 406 distinct tokens. All 500 explicit follow submissions are observed and match the trusted ledger exactly. Live extra investigations occurred on three signals; a sequence of 499 identical skip decisions followed the sole accepted follow. There were no recorded tool-result errors. The trace establishes what was done, not why the Agent chose that strategy. Four retained query files occupy 281,883 bytes; nine local work files occupy 2,726 bytes.

## Reuse in Q1, Q2 and Q3

This same run matches the three registered native 500-case experiment conditions: Q1 full evidence, Q2 Simple harness, and Q3 Luna model. There is no additional run. Q1 and Q2 await their remaining arms.

Q3 now has three completed Simple/Medium runs on the exact same 500 ordered case identities, task/prompt, full evidence projection and dataset version. The native source pins and overlapping peer conditions differ, and each model has only one run. The independent paired category totals are:

| Follow selection | Cases | Counterfactual copied P&L of category |
|---|---:|---:|
| None | 54 | +$17.245955 |
| Astra only | 46 | +$10.644898 |
| Sol only | 72 | −$25.684227 |
| Sol and Astra only | 327 | +$64.521554 |
| All three | 1 | +$0.604676 |

The one Luna copy was shared by both other models. Sol and Astra shared 328 copies, but their unique sets differed substantially. This is a descriptive matched comparison, not an isolated causal effect of model choice. All categories reconstruct the exact run totals, and no individual case identities are published.

## Reproduction

- Job `copy_trading_modeling-d76042410d29`; [actual pinned source 52f747c](https://github.com/realTaki/memebench/tree/52f747c325cb73d234c2e120b9f807f5084f5b70); [formal analyzer](https://github.com/realTaki/memebench/blob/e21ec33e8232c31548074ae35a0e4946f2411143/experiments/native_score.py).
- Batch SHA-256 `03fc31da9228d283bef463bb11cbbfd366614941804ce0ab583e9d368591e1d7`; plan `52d42a856824709b7245a95866fb5b7e5d69c5a735c3e4dd447cb047933f5eae`; evaluator `b75c1324b7159e0d5a6d8871672c174421e62dd8e773d7810721f29c01bf8e71`; ledger `e1cf698d24754187142e5708461ded7625c7ead3461a6c5bb2f8374fb348023f`; accepted-time receipt `2064d51e8b91a1879a49817471c9974ae7ec478712ad60959ff0cdfb26a18304`; server roster `fe2a2d774f227ddaf93d4b209f834e11dd846ecba94521c71e7ed677f45c3be2`; admission `9c8bddc8a839c4224e5cd74ba50f5523e3d9f782606aae9960114c1f99f0a28f`; resources `2eb9fc8396aa533f2f8fca411e52641e2c72565722c9af7eef41ce11ea266ba2`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v6-dynamic-luna-simple-seed42-500.json), including exact registered experiment profiles and three-way aggregate. Matching [old 200-case report](native-direct-pnl-v6-dynamic-simple-seed42-200.md) remains archived. No raw decisions or private session text released.
