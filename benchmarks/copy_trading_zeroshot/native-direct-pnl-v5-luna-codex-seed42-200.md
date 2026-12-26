# ZeroShot: Codex SDK × GPT-6 Luna Medium · 200 cases

**Result:** 200/200 explicit accepted decisions, 85 follows (42.5%), 115 skips. Realized P&L **+$15.91** on $190.20 gross capital (8.36% ROI). No selected timeout or unanswered signal.

| Metric | Current Luna Codex | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 85 (42.5%) | 200 (100%) |
| Gross capital | $190.198411 | $402.458056 |
| Realized P&L | +$15.909227 | +$29.171245 |
| ROI | 8.3645% | 7.2483% |

Independent V1 replay matches every selected evaluator decision. Skips avoided 66 losing signals ($45.169356), missed 48 winning signals ($58.431374), and omitted one flat signal. P&L was $13.262018 below the [same-roster all-follow reference](all-follow-paper-seed42-200.md) with $212.259645 less gross capital. The single historical cohort does not establish causal superiority.

## Native protocol and recovery lineage

Native direct Codex SDK, requested `gpt-6-luna` Medium, subscription OAuth. One fresh agent per signal, full evidence, shared V1 / task V1, seed 42 paper sample and original 300-second deadline, official native search disabled/observed false. Agent 1 CPU/6 GiB; shared MCP 2 CPUs/8 GiB; all 200 selected resource receipts verified.

The original job accepted 83 distinct cases. Its next attempted signal (#84) had an unsubmitted infrastructure failure when the parent completed while a previously dispatched specialist was still running. The scoped repair retains the parent's completed Boolean and timestamp, drains already-started specialist dependencies before durable completion, and allows no new delegation after parent completion. The original deadline, task instruction, data, seed and evaluator rules remain unchanged. The derived recovery source completed only the missing 117 cases (#84–200). No accepted decision was rerun or replaced. The original failed attempt remains separate; original #85 was canceled before the Agent started and has no provider meter.

## Timing and native usage

| Measure | Selected accepted trials | All consumed, known only |
|---|---:|---:|
| Native SDK requested / completed / failed | 368 / 368 / 0 | 372 / 371 / 1 |
| Aggregate input | 43,858,598 | 44,234,890 |
| Aggregate cached input | 36,293,968 | 36,628,700 |
| Aggregate output | 344,942 | 347,387 |
| Reasoning output component | 147,956 | 148,856 |
| Input-weighted cache hit | 82.752230% | 82.804998% |
| Base API-equivalent estimate | $1.29187368 | $1.30059950 + unknown failed turn |

Selected mean Agent time **42.398164 s/task** (8,479.632724 s observed), mean accepted submit latency 42.138649 s. The unsubmitted original #84 consumed an additional 52.092286 observed Agent seconds and 376,292 input/334,732 cached/2,445 output tokens from three completed SDK turns, with one failed specialist turn whose usage was not reported. Do not treat that unknown usage as zero. The canceled-before-Agent trial adds no observed Agent time/meter. Selected estimate 0.645937¢/task; reported all-attempt base estimate differs because diagnostic usage is retained separately.

Pinned Luna rates (USD per million uncached input $0.10, cached $0.01, output $0.50) estimate short-rate base API equivalents, not actual subscription bills. The SDK exposes aggregate turn usage, not individual provider requests, HTTP statuses, returned model identity, request-specific long-context premiums or unobserved cache-write TTL. Largest reported aggregate SDK turn input 294,193 is not a wire request length. There are 144 parent-only selected cases and 56 with parent plus three specialist turns; all 368 selected SDK turns completed.

## Observed evidence and Q2 partial comparison

All 200 explicit selected Booleans match native inference and evaluator records. 2,735 completed MCP calls across all 200 selected cases; no unmatched dispatch. 463 query artifact receipts across 195 cases. 281 matched local command starts/results across 178 cases (276 exit zero, five exit one). Observations describe actual execution, not causal effects.

The same exact ordered 200-case cohort supports the [Q2 harness comparison](../../experiments/Q2-harness-comparison/README.md) with the already verified Pi control. This full Luna Codex job is the Codex Q2 arm; no duplicate inference. Actual anonymous paired aggregate:

| Joint choice | Count | All-follow P&L of category |
|---|---:|---:|
| Both followed | 72 | +$16.937251 |
| Pi only | 31 | +$9.960626 |
| Codex only | 13 | −$1.028024 |
| Both skipped | 84 | +$3.301392 (not realized by either) |

The paired category sums reproduce both reported results; there were 44 differing decisions. Source and recovery conditions differ, Simple remains pending; this is a descriptive partial comparison rather than a causal harness claim.

## Reproduction

- Original job `copy_trading_zeroshot-326cf2b206ce`, [original source bd37b49](https://github.com/realTaki/memebench/tree/bd37b499f29015babd90eaf57b114946c9efb228); recovery job `copy_trading_zeroshot-a0f3aee09547`, [actual derived host source 5ac71cc](https://github.com/realTaki/memebench/tree/5ac71ccecfe84c35592e15d21a20e02914adfb2e), [canonical participant repair 9bed717](https://github.com/realTaki/memebench/tree/9bed7170ac9f9a6049401dc32c47e28050191dcd). Shared evaluator source unchanged. Review commitment `a46c8322ce89bfafc558e95779b3d98cefcba1eaea5c12eb477f917e105c1b98`.
- Batch SHA-256 `8c66193b6103b54c840cf22ff9d2f4f6d56d48ef384d3d1e7fb161035a16ad6d`; ledger `8507fd2c951dd47fd1770ba0d86fe30930e1e8f95353d981892c8e9a608da5a5`; plan `318f6e08b78939221660873267a603020d85fba0741c487daec641af56a8964c`; aggregate `665f44112fd717d95a2586ff787686829e0c15416554e85c25382ccbfd2941b1`; roster `8a9ae9c38a4fa0904d7b8227054fd5b4afa212e586e1a3d99d68e6354e69b528`; admission `f4d2aeed496cfab3e7f6965a91f92e28bc77c83799f9c0d32d8774485768d4da`; resume commitment `2fa87018103cba7b690614415c8e42db1956c0ddfa75b44707116f78375f389f`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v5-luna-codex-seed42-200.json). Historical superseded scores remain archived but not on the current leaderboard. No raw decisions or private session text released.
