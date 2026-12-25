# ZeroShot: Pi × GPT-6.2 Sol Medium (native v5)

**Result:** 200/200 explicit completed decisions, 91 follow (45.5%) and 109 skip. Realized P&L **+$27.25** on $187.35 gross buy capital (14.55% ROI). No timeout, no-answer, rerun or live orders.

| Metric | Current Sol Pi | Same-roster all-follow reference |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 91 (45.5%) | 200 (100%) |
| Gross capital | $187.348561 | $402.458056 |
| Realized P&L | +$27.249863 | +$29.171245 |
| ROI | 14.5450% | 7.2483% |

Independent replay matched all 200 native scores and the [deterministic all-follow reference](all-follow-paper-seed42-200.md) on the same ordered cohort. Of 109 scored skips, 45 would have been profitable and 64 losing. Skips avoided $36.618200 of losses and missed $38.539581 of gains, $1.921382 less P&L than all-follow while using $215.109495 less capital. These are historical counterfactuals, not expected future returns.

## Execution, metering and resources

Native Pi SDK, direct subscription OAuth, requested and provider-returned exact `gpt-6.2-sol`, Medium. One fresh Harbor Agent per trial; 300-second deadline and point-in-time MCP with initial token metadata; seed 42 / 200 paper-sample cases and full evidence. All 200 selected resources verify Agent 1 CPU/6 GiB and one physical shared MCP 2 CPUs/8 GiB, swap zero.

| Measurement | Value |
|---|---:|
| Selected native Agent phase total | 10734.934 s |
| Mean Agent phase per task | 53.675 s |
| Median Agent phase per task | 47.939 s |
| Mean accepted-submission latency | 53.504 s |
| Completed native terminal responses | 1,328 |
| Input / cached input / output tokens | 14,999,363 / 12,304,432 / 260,120 |
| Input-token-weighted cache hit | 82.0330% |
| Maximum individually metered input | 33,916 tokens |
| Base API-equivalent estimated total | $9.2215052 |
| Base API-equivalent estimated cost/task | 4.610753¢ |

The estimate uses [pinned Sol API reference rates](https://github.com/realTaki/memebench/blob/fff17e4d0bceb2bff0a6197d624594b063ca8085/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 2.00, cached input 0.10, output 10.00; observed 2026-12-12). Every observed response is below the 272,000-input-token long-context threshold. SDK terminal data does not expose HTTP status/rate-limit counts; rejected-request usage and cache-write TTL are unobserved, so this is a base API equivalent, not a tariff charge or subscription invoice. Zero incomplete responses were observed. Compaction start/completion counters were zero in all 200 reported native receipts.

Three actual same-MCP samples at 18:21:34, 18:22:29 and 18:22:44 UTC report current memory 6,276,157,440 / 6,934,269,952 / 4,920,029,184 bytes against the cap 8,589,934,592; peak 8,589,955,072 (tiny accounting overshoot), swap/OOM/OOM-kill zero. At terminal, cumulative memory-limit events 263,912, full memory pressure 80.578 s, I/O pressure 274.126 s, 4,753 of 174,952 CPU periods throttled (2.72%) and 596.246 s throttled cumulative. These shared-container samples include overlapping activity and historical cumulative counters; they establish observed resource pressure but not per-question cause.

## Observed evidence use

All 200 explicit inference and evaluator Booleans match the accepted ledger. The visible traces have 2,316 completed MCP calls across all 200 trials, no unmatched dispatch, and 1,140 artifact receipts across all 200. There were 639 matched local calls across 196 trials: 437 Bash (425 exit zero, 12 exit one) and 202 reads (one reported result error). These 13 errors affected 13 distinct trials; sanitized error labels include 11 Traceback, one TypeError and one SyntaxError. These are Agent-local tool observations, not infrastructure retry failures. Python-shaped commands occurred 435 times across 195 trials; actual literal paths are sanitized. 135 trials used OHLCV/candlestick tools (156 calls). The longest equal scored-decision streak was 11; longest interval without local tools was one; no trial omitted MCP. Observed interface use does not establish correctness or private reasoning.

## Reproduction

- Job `copy_trading_zeroshot-41aefb471548`, [execution source fff17e4](https://github.com/realTaki/memebench/tree/fff17e4d0bceb2bff0a6197d624594b063ca8085), [shared MCP source 7f4726d](https://github.com/realTaki/memebench/tree/7f4726d55d34fc1e7b481d303f9ac233b6d7f209).
- Cohort SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`; batch SHA-256 `9829cdc8a701d3e2e7d65453bac5d486c68bee2e359876087cbfe60e83c77075`; ledger SHA-256 `a4701fd2b4d615b8c87d04edc858fd14e38d078568047911d9e5080e6c3f6d7f`; plan SHA-256 `980343d4a60099252e79affe6506550e794143ce943a0553cbd286aa3c313011`.
- [Machine-readable aggregate and evidence commitments](native-direct-pnl-v5-sol-pi-seed42-200.json). The [formal analyzer](../../experiments/native_score.py) and independent replay verified source, profile, roster, instruction, evidence projection, actual returned model and all 200 outcomes. Use the [canonical task/run instructions](../../tasks/copy_trading_zeroshot/README.md) with authorized V1 access. Raw trading/session/credentials and per-case decisions remain private.
