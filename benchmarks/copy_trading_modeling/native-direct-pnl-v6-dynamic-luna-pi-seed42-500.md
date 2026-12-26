# Modeling: Pi × GPT-6 Luna Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 94 follows (18.8%), 406 skips. Realized P&L **+$13.65** on $193.44 gross capital (7.06% ROI). No timeout or unanswered signal.

| Metric | Current Luna Pi | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 94 (18.8%) | 500 (100%) |
| Gross capital | $193.443888 | $1,054.716186 |
| Realized P&L | +$13.648115 | +$67.332856 |
| ROI | 7.0553% | 6.3840% |

Independent task V2 replay matches all 500 evaluator decisions. Skipping avoided 208 losing signals ($116.697827), missed 190 winning signals ($170.382568), and omitted eight flat outcomes. Compared with the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md), P&L was $53.684741 lower using $861.272297 less gross capital. This is one historical cohort, not evidence of causal superiority or future profitability.

## Native execution, timing and cost

One persistent native Pi Agent, direct subscription OAuth, exact returned `gpt-6-luna` Medium. Full evidence; dataset V1 / task V2, seed 42 chronological 500; fit cap 1,800 s, shared live cap 15,000 s. Progressive point-in-time history, keyset pagination and all 500 accepted time/block boundaries independently verified. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB, resource receipt true.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 23.568553 s |
| Live phase | 3,974.993374 s |
| Mean live time/task | 7.949987 s |
| Fit + live | 3,998.561927 s |
| Fit + live/task | 7.997124 s |
| Returned Luna response terminals | 1,325 |
| Input / cached input / output | 177,631,076 / 176,945,430 / 33,266 |
| Input-weighted cache hit | 99.614006% |
| Max individually metered input | 255,478 |
| Reference API-equivalent estimated total | $1.8546519 |
| Estimated task cost | 0.370930¢ |

Pinned Luna reference rates (USD/million uncached $0.10, cached $0.01, output $0.50); all individually metered requests below the 272,000 input-token long-context threshold. The estimate covers observed fit and live terminal input/output, not actual subscription billing. No recorded provider error or missing/incomplete terminal. Native Pi does not expose HTTP status; a zero rate-limit count is not established. One threshold-triggered native compaction in the retained session trace is separately observed; its usage is not isolated by the meter.

## Observed session behavior and retrospective chronology

The native trace contains 1,322 matched tool calls/results; one history query and one shell call in fit, nine history queries, two shell calls and 302 token-market summaries in live. All three shell calls exit zero; no tool errors. All 500 current-signal responses contain non-null name, symbol and first-trade fields; 406 distinct tokens. There are 500 explicit accepted submissions and all booleans/ordinals match the evaluator ledger. The longest identical skip streak is 226. Ten retained query files occupy 769,575 bytes, no retained local work files.

The native session emitted threshold compaction start and completion after 214 submissions (28.219 s elapsed) and completed the run normally. Retrospective same-segment score comparison:

| Observed segment | Followed | Realized P&L | All-follow P&L |
|---|---:|---:|---:|
| Before compaction (214) | 89 (41.59%) | +$16.725457 | +$53.114985 |
| After compaction (286) | 5 (1.75%) | −$3.077342 | +$14.217871 |
| After last market summary (198; subset of above) | 0 (0%) | $0.000000 | −$4.820374 |

The last market-summary call was for signal ordinal 302; the following 198 signals had no extra history, market or local analysis call and all were skipped, while current-signal and submit calls continued. The fixed chronological market mix changed: before compaction 105 profitable/107 losing/2 flat, after 122/158/6. This is an observed association in one run, not evidence that compaction caused the strategy shift or that the Agent had a particular motive.

## Q2 reuse and matched partial comparison

This exact registered full native Modeling run is Q2's Pi arm. Matched to the [Luna Simple 500 run](native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md), the anonymous joint categories are 405 both skipped, 94 Pi-only (+$13.648115), one Simple-only (+$0.604676), and no common follow. The 405 both-skipped signals would earn +$53.080065 if followed. Same ordered cohort, prompt, full evidence and requested Luna Medium; distinct harness/source/peer conditions, one run each. Codex remains pending; no isolated causal effect claimed.

## Reproduction

- Job `copy_trading_modeling-f82b6738f120`; [actual pinned source b81554e](https://github.com/realTaki/memebench/tree/b81554e2e433a6d83435dae575f7fa80f93701d3); [formal analyzer](https://github.com/realTaki/memebench/blob/b80bdf033692ad3d9ba865c4c4deddda9c81fd24/experiments/native_score.py).
- Batch SHA-256 `a030521aa9ced7a5ea2cd806169bc024ab169773db7fb28fe42ca7d8b41ed6ec`; plan `3cde60b17799b5f5b64cbfe75e3d7b3d57f0a8cb8feaf8a175565b5ff8d93a16`; evaluator `6997eac3d87e084777c383bb94fc364a52185621118303c3814da57c0b5226fc`; ledger `72a835ef5d8d9dcb7548ee8b3b4ba81d83f42a623c5334fc114818ccedc8597e`; accepted-time receipt `ab2007711e974a9d587fc0904d0d3018986460a190ba6a62ea9adc1f2e7396ea`; server roster `20aa5e747ca932d6a6f89616bdb2ddf4abeb2c32fe90f3f5222e271ea05fee07`; admission `b834eb8e80af27ef0bf902d5bd5f881a80e258f2b08131a5dbdfc2c7134af569`; resources `0886b7ddcc42b61b0d59aee1ddcfac69bfcf86d642ea6f72b7d431c0a394de11`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v6-dynamic-luna-pi-seed42-500.json). Matching [old 200-case report](native-direct-pnl-v6-dynamic-pi-seed42-200.md) remains archived. No raw decisions or private session text released.
