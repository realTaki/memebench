# ZeroShot: Simple Agent × GPT-6.2 Sol Medium (native v5)

**Result:** 200/200 explicit completed decisions, 99 follow (49.5%) and 101 skip. Realized P&L **+$21.54** on $229.49 gross buy capital (9.38% ROI). One reviewed infrastructure-interrupted unsubmitted trial was replaced; no final timeout/no-answer or live orders.

| Metric | Current Sol Simple | Same-roster all-follow reference |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 99 (49.5%) | 200 (100%) |
| Gross capital | $229.491194 | $402.458056 |
| Realized P&L | +$21.536537 | +$29.171245 |
| ROI | 9.3845% | 7.2483% |

Independent replay matched all 200 native scores and the [deterministic all-follow reference](all-follow-paper-seed42-200.md) on the same ordered cohort. Of 101 skips, 45 would have been profitable and 56 losing: skips avoided $30.137605 in losses and missed $37.772313 in gains, $7.634708 less P&L than all-follow with $172.966862 less capital. These are realized historical counterfactuals, not expected future returns. The [Sol Pi full group](native-direct-pnl-v5-sol-pi-seed42-200.md) followed 91/200 for +$27.25 (14.55% ROI); these two individual observed executions differ in harness, timing and peer overlap and do not isolate a causal harness effect.

## Execution, metering and recovery

Native Simple Agent, direct subscription OAuth, requested and provider-returned exact `gpt-6.2-sol`, Medium. One fresh Harbor Agent per scored trial; 300-second deadline and point-in-time MCP with initial token metadata; seed 42 / 200 paper-sample cases and full evidence. All 200 selected resource receipts verify Agent 1 CPU/6 GiB and the same shared physical MCP 2 CPUs/8 GiB, swap zero. Both portions preserve the exact participant image and evaluator image.

| Measurement | Value |
|---|---:|
| Selected native Agent phase total | 11156.975 s |
| Mean Agent phase per scored task | 55.785 s |
| Median Agent phase per task | 48.029 s |
| Mean accepted-submission latency | 55.616 s |
| Selected HTTP 200 / native terminal | 1,320 / 1,320 |
| Selected input / cached input / output tokens | 14,094,741 / 9,979,599 / 242,993 |
| Input-token-weighted cache hit | 70.8037% |
| Maximum individually metered input | 34,908 tokens |
| Base API-equivalent estimated total | $11.6581739 |
| Base API-equivalent estimated cost/task | 5.829087¢ |
| Known all-consumed base API estimate | $11.6632131 |

The estimates use [pinned Sol API reference rates](https://github.com/realTaki/memebench/blob/d1e9152fb60a044290f06516937643af13c9cab5/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 2.00, cached input 0.10, output 10.00; observed 2026-12-12). All observed selected requests are below the 272,000-input-token long-context threshold. Rejected-request usage and cache-write TTL are unobserved; these are base API equivalents, not tariff charges or subscription invoices. The selected meters contain only HTTP 200 and completed terminal responses; zero recorded Simple context compaction completions/failures in the 200 selected meter files.

The original source `d1e9152` preserved accepted ordinals 1–121. Its #122 hit a reviewed native tool transport read error after a completed provider response, before any accepted submission (unanswered evaluator, no Boolean). It is not scored. This attempt consumed 6.856890 Agent seconds and one observed HTTP 200 / completed exact Sol response (5,048 input / 3,072 cached / 78 output, base $0.0050392). Original #123 was canceled before Agent execution and had no meter or phase duration. The reviewed transport recovery at host source `11ec911` bound the same original participant source and exact image `729fdb46...`, and shared evaluator source `7f4726d` and image `73d2aa1d...`, before running only missing ordinals 122–200. The earlier 121 accepted answers are unchanged. Known 201 consumed Agent phases total 11163.832194 s; the pre-Agent cancellation has no fabricated duration or usage. Both selected and consumed aggregates are explicit in the machine-readable report.

Three same-physical-MCP samples at 16:45:55, 18:22:49 and 18:23:29 UTC show current memory 8,464,605,184 / 4,934,508,544 / 4,911,767,552 bytes against cap 8,589,934,592; final peak 8,589,955,072 (tiny accounting overshoot), swap/OOM/OOM-kill zero. At last outcome, cumulative memory-limit events 263,912, full memory pressure 80.578 s, I/O pressure 274.128 s, 4,753 of 175,115 CPU periods throttled (2.71%), 596.246 s throttled cumulative. These shared-container samples are instantaneous and lifetime-cumulative, including overlapping lanes. They do not establish the per-request cause of the reviewed transport error or an isolated performance effect.

## Observed evidence use

All 200 selected explicit inference and evaluator Booleans match the accepted ledger. All 200 used MCP (2,402 matched completed calls); 198 received query artifacts (1,108 receipts). There were 569 matched local shell calls in 187 trials, 556 exit zero, 12 exit one, one exit two on 12 distinct trials. Python-shaped commands occurred in 484 calls across 187 trials; 446 commands had file-read shapes and all 187 corresponding trials also had query-artifact receipts. Literal shell command paths are sanitized; exact file linkage is unobserved. 129 trials used OHLCV tools (139 calls). Longest equal-decision streak seven; longest no-local streak two; none omitted MCP. Local tool failures are Agent behaviors and distinct from the reviewed infrastructure interruption.

## Reproduction and experiment reuse

- Original job `copy_trading_zeroshot-c188de3942c0`, [participant source d1e9152](https://github.com/realTaki/memebench/tree/d1e9152fb60a044290f06516937643af13c9cab5), resumed job `copy_trading_zeroshot-4e0a9c78c87d`, [reviewed host source 11ec911](https://github.com/realTaki/memebench/tree/11ec9116469548df60a78fe5c9cf96de77dbd673), [shared MCP source 7f4726d](https://github.com/realTaki/memebench/tree/7f4726d55d34fc1e7b481d303f9ac233b6d7f209).
- Exact cohort SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`; batch SHA-256 `c738812859b77e38f0f0a344444cca85edfbf6926ec80bd4a00f9e5a7304c9c9`; combined ledger SHA-256 `d5514bb5a71bc02765392a51b012f7d5b670ff71ffeb375f7437cb50e25a1730`; plan SHA-256 `3d0f6cd0de1922d241c8aa2c6a792fc60e150cbc15d419e06d1a9b93f691c33f`.
- [Machine-readable aggregate and evidence commitments](native-direct-pnl-v5-sol-simple-seed42-200.json). The [formal analyzer](../../experiments/native_score.py) and independent replay verify all exact source/profile/roster/prompt/evidence, model identity and 200 accepted decisions. This exact full native group is the [Q3](../../experiments/Q3-model-comparison/README.md) ZeroShot Sol arm; reuse it rather than duplicating inference. Use the [canonical task/run instructions](../../tasks/copy_trading_zeroshot/README.md) with authorized V1 access. Raw records, per-case private decisions/sessions and credentials are not published.
