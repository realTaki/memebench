# ZeroShot: Pi × GPT-6.3 Astra Medium (native v5)

**Result:** 200 scored trials, 197 explicit answers and three genuine 300-second timeouts scored as no-follow. 92 follow (46.0%), realized P&L **+$17.14** on $219.99 gross buy capital (7.79% ROI). No reruns or live orders.

| Metric | Current Astra Pi | Same-roster all-follow reference |
|---|---:|---:|
| Scored cases | 200 | 200 |
| Followed | 92 (46.0%) | 200 (100%) |
| Explicit skip / timeout skip | 105 / 3 | — |
| Gross capital | $219.986039 | $402.458056 |
| Realized P&L | +$17.142653 | +$29.171245 |
| ROI | 7.7926% | 7.2483% |

Independent replay matched all 200 native scores and the [deterministic all-follow reference](all-follow-paper-seed42-200.md) on the same ordered cohort. Of 108 scored skips, 45 would have been profitable and 63 losing; skips avoided $30.521815 in losses and missed $42.550407 in gains. P&L was $12.028592 lower than all-follow while using $182.472017 less capital. Of the three timed-out opportunities, two would have yielded $2.383120 in gains and one would have lost $0.462615. These historical deterministic counterfactuals do not change the official timeout score and are not expected future returns.

The current [Astra Simple full native group](native-direct-pnl-v5-astra-simple-seed42-200.md) followed 87/200 for +$24.91 (12.12% ROI), versus Pi's 92/200 for +$17.14. These are observed individual executions with different harnesses, source and peer activity, not an isolated causal harness effect; the registered Q3 Astra arm remains Simple, and this Pi result does not replace it.

## Execution, metering, and natural timeouts

Native Pi SDK, direct subscription OAuth, requested and provider-returned exact `gpt-6.3-astra`, Medium. One fresh Harbor Agent per trial; 300-second deadline and point-in-time MCP with initial token metadata, seed 42 / 200 paper-sample cases; full evidence. All selected resource receipts verified Agent 1 CPU/6 GiB and one shared MCP 2 CPUs/8 GiB, swap zero.

| Measurement | Value |
|---|---:|
| Selected native Agent phase total | 10003.380 s |
| Mean Agent phase per scored task (incl. timeouts) | 50.017 s |
| Median Agent phase per scored task | 42.760 s |
| Answered-only mean Agent phase | 46.209 s |
| Answered-only mean submission latency | 46.041 s |
| Native terminal responses | 1,180 |
| Input / cached input / output tokens | 11,037,563 / 8,805,707 / 154,489 |
| Input-token-weighted cache hit | 79.7794% |
| Maximum metered input per request | 23,999 tokens |
| Base API-equivalent estimated total | $27.5566908 |
| Base API-equivalent estimated cost/task | 13.778345¢ |

The estimate uses [pinned Astra standard API reference rates](https://github.com/realTaki/memebench/blob/7f4726d55d34fc1e7b481d303f9ac233b6d7f209/tasks/copy_trading_zeroshot/api_reference_rates.json) (USD per million: uncached input 8.00, cached input 0.40, output 40.00; observed 2026-12-12). It includes measured terminal usage for all 200 scored trials, including the three timeouts. All individually observed requests are below the 272,000-input-token long-context threshold. Pi's meter records native terminal responses, not wire HTTP status or rate-limit counts. Rejected-request usage and cache-write TTL are unobserved; this is a base equivalent, not a tariff charge or subscription invoice. No incomplete native response or explicit provider-error event was observed. Native compaction start/completion counts were reported as zero in 197 answered trials; the three timeouts lack such counters.

### Natural timeout audit

The three timeout receipts have `AgentTimeoutError`, no accepted Boolean, and no inference result. The score's existing policy converts these to no-follow, separate from 105 explicit skips.

| Signal | Agent wall seconds | MCP dispatched/completed | Last MCP completion from Agent start | Native terminal receipts |
|---|---:|---:|---:|---:|
| #69 | 300.088 | 9/9 | 14.544 s | 3 |
| #89 | 300.096 | 9/9 | 12.042 s | 2 |
| #173 | 300.082 | 5/5 | 12.389 s | 2 |

The final MCP responses were complete; #69 and #173 also had a subsequent successful local read. #89 recorded no local call. No failure event beyond the deadline expiry establishes the internal cause. In particular, completed MCP return does not prove the provider or the Agent was still progressing afterward. These three trials remain in the primary score and are not rerun.

Two sampled cgroup receipts match the same physical MCP container and the verified limit. At 13:30:28 UTC it was using 8,589,676,544 bytes against the 8,589,934,592-byte limit; at 14:17:41 UTC, 7,335,870,464 bytes. Both samples report peak 8,589,950,976 bytes (tiny accounting overshoot), swap 0, OOM 0 and OOM-kill 0. Cumulative memory-limit events rose from 46,931 to 87,065; cumulative full memory pressure 25.177→33.351 s, I/O pressure 110.403→142.172 s, CPU throttled-period fraction 2.64%→2.56%. These indicate shared-container pressure but are lifetime counters/snapshots, not per-question attribution. Peer activity and any relationship to timeouts are not isolated by these data.

## Observed evidence use

All 197 explicit native inference Booleans and evaluator receipts match the accepted ledger; all three timeouts independently reconcile to false under the existing score policy. Every one of 200 trials used MCP (1,872 completions, no unmatched dispatched requests). 198 trials received query artifacts (1,006 receipts), 92 used OHLCV/candlestick tools (104 calls). There were 560 matched native local calls across 196 trials: 381 Bash, 170 reads and nine writes. Of 381 Bash results, 324 exited zero and 57 exited 1 on 53 distinct trials; sanitized returned error labels include 34 SyntaxError and 23 Traceback occurrences, with overlapping TypeError/ValueError labels. These are participant-local tool observations, not infrastructure retry failures. Python-shaped commands appear in 380 calls across 192 trials; literal local paths are sanitized and cannot be linked exactly to files. The longest equal scored-Boolean streak was seven, the longest without a local call was two, and no case omitted MCP. Raw commands, sessions and decisions remain private.

## Reproduction

- Job `copy_trading_zeroshot-47ab19b98e21`, [execution source 7f4726d](https://github.com/realTaki/memebench/tree/7f4726d55d34fc1e7b481d303f9ac233b6d7f209), actual plan pins the same service source; the verified shared MCP container is not rebuilt per case.
- Exact cohort SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`; batch SHA-256 `daf2be18cbada0b21d18e7d4bdfe4494030b61e52474ad71d3dfca07020cea19`; ledger SHA-256 `9aa01ec6fa2544cbbcc8f48b575581fc503470b3331cc99527e22bbb40eea909`; plan SHA-256 `811fe9a0c2b1ecbc9ffc18e804d48fc10fb6689443cd3e57c7c203a47d6e1324`.
- [Machine-readable aggregate and evidence commitments](native-direct-pnl-v5-astra-pi-seed42-200.json). The [formal analyzer](../../experiments/native_score.py) and independent canonical replay verified source/profile/roster/prompt/full evidence, actual provider-returned model and all 200 scored outcomes. Use the [canonical task and runner](../../tasks/copy_trading_zeroshot/README.md) with authorized V1 access. No raw trading records, private per-case decisions, local sessions or credentials are published.
