# ZeroShot: Codex SDK × GPT-6.2 Sol Medium (native v5)

**Result:** 200/200 explicit completed decisions, 89 follow (44.5%) and 111 skip. Realized historical P&L **+$16.06** on $207.39 gross capital (7.74% ROI). No timeout, no-answer, replacement or resumed decision.

| Metric | Current Sol Codex SDK | Same-roster all-follow reference |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 89 (44.5%) | 200 (100%) |
| Gross capital | $207.391644 | $402.458056 |
| Realized P&L | +$16.055561 | +$29.171245 |
| ROI | 7.7417% | 7.2483% |

Independent replay matched all 200 scores and the [deterministic all-follow reference](all-follow-paper-seed42-200.md). The 111 skips avoided 64 losses ($28.707481) and missed 47 gains ($41.823165), so total P&L was $13.115683 below all-follow, with $195.066412 less gross capital. This is a same-roster historical comparison, not evidence of future profitability.

## Execution and measured usage

Native Codex SDK 0.174.0, direct subscription OAuth, requested exact `gpt-6.2-sol`, Medium; the SDK does not expose provider-returned model or individual HTTP statuses. One fresh Harbor Agent per case, 300-second deadline, point-in-time MCP and initial metadata. Full evidence, seed 42, 200 paper-sample cases, exact V1 release. All 200 native resource receipts verify Agent 1 CPU/6 GiB and one physical MCP 2 CPUs/8 GiB, swap zero. All 200 native turns requested and completed with official web search disabled and no observed search; no SDK failure/interruption/missing completion. Underlying wire-level failures and retries are not exposed.

| Measurement | Value |
|---|---:|
| Selected native Agent phase total | 11,978.750 s |
| Mean Agent phase per scored task | 59.893749 s |
| Median Agent phase per task | 52.716153 s |
| Mean accepted-submission latency | 59.610091 s |
| Native SDK requested / completed turns | 200 / 200 |
| Aggregate input / cached input / output tokens | 33,642,875 / 29,102,197 / 353,375 |
| Input-token-weighted cache hit | 86.5033% |
| Reported reasoning output component | 34,616 |
| Maximum aggregate input per SDK turn | 510,151 |
| Base API-equivalent estimated total | $15.5253257 |
| Base API-equivalent estimated cost/task | 7.762663¢ |

The [pinned Sol reference rates](https://github.com/realTaki/memebench/blob/6eed532a0dc7c8ee511e39d6d5a500be7fa46078/tasks/copy_trading_zeroshot/api_reference_rates.json) are USD per million uncached input 2.00, cached input 0.10, and output 10.00 (observed 2026-12-12). These are short-context base API equivalents on whole-turn SDK usage, not billing. Individual wire request lengths/counts, long-context premiums, rejected-request usage and cache-write TTL are unavailable, so a whole-turn total must not be interpreted as one request. Native reasoning tokens are included in output, not added twice; SDK compaction counts are unobserved.

The physical MCP final-trial snapshot at 22:33:19 UTC recorded 2,863,095,808 bytes current memory and peak at the 8,589,934,592-byte cap, swap/OOM/OOM-kill zero, 35,212 memory-limit events, cumulative memory/I/O full pressure 35.672/115.575 s and CPU throttling 2,286 of 85,144 periods (2.68%, cumulative 274.527 s). These lifetime and instantaneous counters include prior overlapping Terra Simple work and cannot establish per-trial latency causes.

## Observed evidence use

All 200 inference Booleans match evaluator and accepted ledger decisions. Each trial investigated using MCP and local commands: 2,738 matched MCP completions, 1,434 query-artifact receipts, 777 observed command starts and corresponding ends (712 exit zero, 60 exit one, five exit two). Python-shaped commands occurred in all 200 trials (469 commands); 112 trials used OHLCV/candlestick tools (114 calls). Literal paths are sanitized, so exact command-to-artifact linkage is not observed. Longest equal-decision streak nine. Local command failures did not prevent completed submissions; no causal claims about evidence use follow from these traces.

## Reproduction

- Job `copy_trading_zeroshot-8d138fd8f733`; [participant, host and evaluator source 6eed532](https://github.com/realTaki/memebench/tree/6eed532a0dc7c8ee511e39d6d5a500be7fa46078).
- Cohort SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`; batch `0f23e12eaf641ec352a7b0ec34ce924701d149eeb5c81917a3c1e0cbaa0aa0aa`; ledger `afe26ae2c47a22df2491395f2e1379b444d81bb7e7c4bdda0fb2d4da42ca7af7`; plan `6dd53ae3705690e5b0396b66f38e8d82fec82d1c9405d6e6e3cb54fcad914ee4`; final physical MCP snapshot `b3b70d4eba65395d02db071cbb7f774978b41501783391d9300beb01c9942b30`.
- [Machine-readable aggregate and evidence commitments](native-direct-pnl-v5-sol-codex-seed42-200.json), [pinned formal analyzer](https://github.com/realTaki/memebench/blob/6eed532a0dc7c8ee511e39d6d5a500be7fa46078/experiments/native_score.py) and [canonical task/run instructions](../../tasks/copy_trading_zeroshot/README.md). Sol Codex is a current full-evidence benchmark comparator, not an additional Q1–Q4 arm. Individual decisions, private raw records and credentials are not published.
