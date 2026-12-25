# ZeroShot: Simple Agent × GPT-6.1 Terra Medium (native v5)

**Result:** 200/200 explicit completed decisions, 95 follow (47.5%) and 105 skip. Realized historical P&L **+$33.55** on $202.72 gross buy capital (16.55% ROI). No timeout, no-answer, reviewed invalidated attempt or rerun.

| Metric | Current Terra Simple | Same-roster all-follow reference |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 95 (47.5%) | 200 (100%) |
| Gross capital | $202.724870 | $402.458056 |
| Realized P&L | +$33.546400 | +$29.171245 |
| ROI | 16.5477% | 7.2483% |

Independent replay matched all 200 native scores and the [deterministic all-follow reference](all-follow-paper-seed42-200.md). Of 105 skips, 44 would have been profitable, 60 losing and one flat. Skips avoided $43.938113 in losses and missed $39.562958 in gains: realized P&L exceeded all-follow by $4.375155 using $199.733186 less gross capital. This is a historical same-roster comparison, not a forecast or a causal effect.

## Execution and measured usage

Native Simple Agent 1.8.0, direct subscription OAuth, requested and provider-returned exact `gpt-6.1-terra`, Medium. One fresh Harbor Agent per scored trial, 300-second deadline, point-in-time MCP and initial token metadata. Seed 42 / 200 paper-sample cases and full evidence. All 200 selected resource receipts verify Agent 1 CPU/6 GiB and one physical MCP 2 CPUs/8 GiB, swap zero. No proxy, replacement, or resumed decisions.

| Measurement | Value |
|---|---:|
| Selected native Agent phase total | 7,522.657 s |
| Mean Agent phase per scored task | 37.613287 s |
| Median Agent phase per task | 35.870748 s |
| Mean accepted-submission latency | 37.447034 s |
| Selected HTTP 200 / native terminal | 1,735 / 1,735 |
| Selected input / cached input / output tokens | 8,472,351 / 6,184,107 / 297,763 |
| Input-token-weighted cache hit | 72.9916% |
| Cache-hit request fraction | 99.0202% |
| Maximum individually metered input | 9,858 tokens |
| Base API-equivalent estimated total | $4.08626435 |
| Base API-equivalent estimated cost/task | 2.043132¢ |

The [pinned Terra API reference rates](https://github.com/realTaki/memebench/blob/6eed532a0dc7c8ee511e39d6d5a500be7fa46078/tasks/copy_trading_zeroshot/api_reference_rates.json) are USD per million uncached input 1.00, cached input 0.05 and output 5.00 (observed 2026-12-13). No observed request exceeds the 272,000 long-context threshold. Estimates are API equivalents, not a subscription bill; cache-write TTL fees are unobserved. All consumed Agent phases and selected phases equal the same 200 attempts. No recorded native meter error, incomplete response, or Simple context compaction completion/failure.

At the natural terminal time 21:18:18 UTC, the same shared MCP snapshot recorded current memory 5,140,877,312 bytes, peak at the 8,589,934,592 byte cap, swap/OOM/OOM-kill zero, 35,212 memory-limit events, full memory/I/O pressure 31.006/84.103 s, and 2,052 of 65,579 CPU periods throttled (3.13%, cumulative 243.748 s). These are lifetime/instantaneous shared physical-container readings with the surviving Sol Codex peer, not per-task latency or causation.

## Observed evidence and decisions

All 200 selected explicit native inference and evaluator Booleans match the accepted ledger. All 200 used MCP, with 3,575 completed matched tool calls and 618 query-artifact receipts across all 200. There were 90 matched local shell commands in 80 trials, all exit zero; 75 Python-shaped commands in 72 trials, and 19 OHLCV calls in 19 trials. Literal command paths are sanitized, so exact local file linkage is unobserved. Longest equal-decision streak nine; longest no-local streak ten; no case omitted MCP. No model rationale or causal inference follows solely from these traces.

## Reproduction

- Job `copy_trading_zeroshot-cdf4adc86e6e`; [source/participant/MCP commit 6eed532](https://github.com/realTaki/memebench/tree/6eed532a0dc7c8ee511e39d6d5a500be7fa46078).
- Cohort SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`; batch `96fa895b761dc6be12a82e629fc04119c427063402fd517645792818b493923b`; ledger `a26c3d1934ae1a90a93652647766cfc0e2d1c464733edbbb3fe82b47c78474d4`; plan `72bcd28b22a1d92d1961746158fd5ae2b063c800e4057581dc5ff22565675509`; terminal cgroup snapshot `befdd656ee6361cff4ffccfb536adb3199487f1cb1330ee7b58b25fcdea54055`.
- [Machine-readable aggregate and evidence commitments](native-direct-pnl-v5-terra-simple-seed42-200.json), [formal analyzer](../../experiments/native_score.py) and [canonical task/run instructions](../../tasks/copy_trading_zeroshot/README.md). Terra is a current full-evidence benchmark comparator, not a separately registered Q1–Q4 arm. Raw records, individual decisions/session content and credentials are not published. Existing dataset/task V1 pins remain unchanged.
