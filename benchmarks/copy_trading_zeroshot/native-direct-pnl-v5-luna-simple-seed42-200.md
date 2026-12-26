# ZeroShot: Simple × GPT-6 Luna Medium · 200 cases

**Result:** 200/200 answered, 81 follows (40.5%), 119 skips. Realized simulated P&L **−$4.96** on $171.91 gross capital (−2.88% ROI). Zero timeout, no-answer or provider rejection in this fresh full-cohort run.

| Metric | Current Luna Simple | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 81 (40.5%) | 200 (100%) |
| Gross capital | $171.910695 | $402.458056 |
| Realized P&L | −$4.958250 | +$29.171245 |
| ROI | −2.8842% | 7.2483% |

Independent official task V1 replay matches all 200 evaluator, inference and decision records. Skipping avoided 63 losing signals ($39.326410), missed 55 winners ($73.455906), and omitted one flat signal. Compared with the [same-roster all-follow baseline](all-follow-paper-seed42-200.md), P&L is $34.129495 lower on $230.547361 less gross capital. One historical cohort, not evidence of future profitability.

## Native execution

Fresh native Simple Agent per case, direct subscription OAuth, exact returned `gpt-6-luna` Medium. Dataset and task V1, seed 42 paper cohort, 300-second Agent limit per case. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB, swap off; all 200 resource receipts verified. This is a new complete run, not a resume of either prior stopped run.

| Measurement | Actual |
|---|---:|
| Agent phase total | 5,152.923521 s |
| Mean Agent time/task | 25.764618 s |
| Median Agent time/task | 20.151294 s |
| Mean submission latency | 25.597701 s |
| HTTP 200 / exact Luna terminal responses | 845 / 845 |
| Input / cached input / output | 5,996,727 / 4,231,379 / 90,117 |
| Input-weighted cache hit | 70.561475% |
| Max individually metered input | 16,941 |
| Reference API-equivalent total | $0.26390709 |
| Estimated cost/task | 0.131954¢ |

Every measured input was below the 272k long-context threshold. Reference Luna rates USD/million uncached $0.10, cached $0.01 and output $0.50; not actual subscription billing. No 429, invalid-request stream failure, missing/incomplete terminal, or observed compaction. Earlier failures in full #139 and restricted Q1 #178 used an older error-logging path; a cause cannot be recovered from the limited historical record. This freshly executed cohort used the qualified instrumented native path, without rewriting previous requests, decisions or logs; old attempts are not included in the score or cost.

## Actual behavior

The matched visible trace contains 3,149 tool calls/results, including all 200 explicit submissions. All 200 independent cases obtained a structured market summary; 94 also obtained a structured wallet or token history response. Thus Q1 full-evidence ZeroShot market/history read coverage is **200/200** (100%), measured over unique independent cases including parent and delegated specialists; no fit phase. The evaluator recorded 2,803 completed MCP tool calls, 606 query-file receipts across 191 cases, and 66 local tool invocations across 53 cases, with one recorded local failure and all 200 final valid answers. Separate experiment masks and Modeling use their own cohorts and evidence tool definitions.

## Q2 and Q3 complete matched comparisons

This verified full-evidence run is also the registered Q1 full control, Q2 Simple harness and Q3 Luna arm; it is not an extra inference run. Same ordered 200-case cohort, prompt, full evidence and proof; each arm has one run with distinct executable source/transport recovery and actual peer load. The exact anonymous joint counts and aggregate replay P&L are descriptive only.

### Q2: Luna Medium across three native harnesses

| Follow selection | Cases | Copied P&L if selected |
|---|---:|---:|
| None | 77 | +$8.865844 |
| Codex | 7 | +$4.840516 |
| Pi | 20 | +$6.099784 |
| Pi + Codex | 15 | +$14.323352 |
| Simple | 7 | −$5.564452 |
| Simple + Codex | 6 | −$5.868540 |
| Simple + Pi | 11 | +$3.860843 |
| Simple + Pi + Codex | 57 | +$2.613899 |

All three followed 57 cases, all three skipped 77, and the three-way overlap earned only +$2.61. The 7 Simple-only choices lost $5.56. These are matched categories, not a causal comparison of harness choices.

### Q3: Simple Agent / Medium across models

| Follow selection | Cases | Copied P&L if selected |
|---|---:|---:|
| None | 73 | +$4.652068 |
| Astra | 7 | −$0.413473 |
| Sol | 13 | +$4.163007 |
| Sol + Astra | 26 | +$25.727893 |
| Luna | 14 | +$4.358419 |
| Luna + Astra | 7 | −$0.962307 |
| Luna + Sol | 13 | −$8.909806 |
| Luna + Sol + Astra | 47 | +$0.555443 |

All three followed 47 cases and all skipped 73. The 26 Sol+Astra-only choices earned +$25.73, while the 13 Luna+Sol-only choices lost $8.91. The score and economic contrast retain all 200; no case IDs are released.

## Reproduction

- Job `copy_trading_zeroshot-1fcb0861fbd8`, [actual pinned source](https://github.com/realTaki/memebench/tree/714d1dd13171b8838b6dcd9f224b034b55412979), shared MCP source `6b7cb547514a2ead5521666b68c0c3862dfefef0`, image and source pin independently verified.
- Batch SHA-256 `6c06b36729ffb40cf1e1d900f961dd2d5003be483754093fcaea58ae60a15b62`, plan `cf5e3e1917942991dcece53af546ef2ad050dd72ab8cee5573202ab4f9e235ea`, roster `46af13f853e9c06ad925e94d52ea92d8c922a9c6b8093316b13ddfaff4c274f2`, ledger `df95422862d09365238ad4995e4906bfd55c31c7764427f577c35396051e21f5`, aggregate `bfbae5d6cc7eec1f42271dabb698cc0bc786afe19e4d5b2833822fdc2e418216`, resource receipt `089ee35a7284fb3404b8ff6f23bbadec68d9e288e56aaaf4667e9031cfe348c6`.
- [Analyzer](https://github.com/realTaki/memebench/blob/9635decb092eaa1d634849398a2579f66ce1b688/experiments/native_score.py), [machine-readable aggregate](native-direct-pnl-v5-luna-simple-seed42-200.json). Old experiment and stopped-run evidence remain archived; no raw private traces, decision rows or credentials released.
