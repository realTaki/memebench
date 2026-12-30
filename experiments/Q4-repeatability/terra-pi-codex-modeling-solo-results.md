# Terra Medium · Pi and Codex · Modeling500 solo repetitions

The [prospective six-slot plan](terra-pi-codex-modeling-solo-plan.md) is separate from both the completed [Terra Simple solo triplet](terra-simple-modeling-solo-results.md) and the earlier Luna peer-loaded Q4 repetitions. Each run has an independent fit, one native Agent and one physical MCP, identical full evidence, official V2 seed-42 chronological 500 cases, prompt and frozen persistent provider-block STOP policy. The earlier full-core runs are not repeats in this cohort.

**Verified 2/6:** Pi R1 and Codex R1 complete. Pi R2/R3 and Codex R2/R3 remain unverified; no within-harness repeatability estimate until sufficient independent terminal results.

| Metric | Pi R1 | Codex R1 | Fixed all-follow |
| --- | ---: | ---: | ---: |
| Scored / followed | 500 / 265 | 500 / 178 | 500 / 500 |
| Follow rate | 53.0% | 35.6% | 100% |
| Gross capital | $546.80 | $315.51 | $1,054.72 |
| Net P&L | **+$68.22** | **+$76.25** | +$67.33 |
| ROI | 12.48% | 24.17% | 6.38% |

Pi R1 finished naturally at 01:56:58 UTC on 2026-12-30 (coordinator exit 0 and END0). Exact native scorer plus separate V2 ledger replay agreed on every accepted ordinal and full outcome. The actual native fit was 25.627 s; live 4,096.085 s (8.192 s/task); combined 8.243 s/task. No peer observed, native errors, provider blocks or missing final terminal responses observed.

| Measured native Pi quantity | R1 |
| --- | ---: |
| Completed native Terra responses | 38 |
| Input tokens | 443,414 |
| Cached input tokens | 422,372 |
| Uncached input tokens | 21,042 |
| Output tokens | 4,845 |
| Input + output/task (cache hit) | 896.518 (95.25455%) |
| Uncached input/task | 42.084 |
| Output/task | 9.690 |

Pi's native telemetry contains terminal-response usage rather than a complete HTTP request counter or compaction counter. Its 38 native response completions are not 500 isolated model calls: the persistent Agent chose to use native tools, including 17 completed Bash operations. No model-specific subscription cost or causal attribution follows from the token count.

[Execution source 7601359](https://github.com/realTaki/memebench/tree/7601359704376f8b2efa692f86113f41450a223c), actual independent terminal receipt `b8e2af1ba9cc56bc21b84cddb2059d3a582c34442835ba71356a53213c7837ec`, ledger `5744872154a6cb8fe11595fe69d3b0691679f937da9ac7ee3421b450e759b5ac`, batch `d3cf9e68e26dffad207ad089076359793fe1e1cfb1369b5c7a5f181626dc5626`. The [machine-readable report](terra-pi-codex-modeling-solo-results.json) records aggregate metrics and byte hashes; no raw case identities or transcript contents are exported.


## Codex R1 verified terminal

Codex R1 finished naturally at 03:27:14 UTC on 2026-12-30 (coordinator exit 0 and END0). Exact native scorer and separate V2 ledger replay agreed on all 500 accepted ordinals and full score. The actual native fit was 412.340 s; live 4,674.985 s (9.350 s/task); combined 10.175 s/task. One native SDK turn was requested and completed with requested Terra identity, web search disabled and unobserved. SDK telemetry does not independently report returned model identity or internal HTTP/compaction counters; no native turn failure/interruption or provider block was observed. Retained tool trace reached its instrumentation cap (222 paired command records), not a total execution count. No peer overlapped.

| Measured native Codex SDK quantity | R1 |
| --- | ---: |
| Complete SDK turns | 1 |
| Input tokens | 10,798,600 |
| Cached input tokens | 10,742,956 |
| Uncached input tokens | 55,644 |
| Output tokens | 14,615 |
| Input + output/task (cache hit) | 21,626.430 (99.48471%) |
| Uncached input/task | 111.288 |
| Output/task | 29.230 |

Pi's terminal-response telemetry and Codex's aggregate SDK-turn telemetry are distinct measurement scopes. Neither is a subscription-cost meter, and one run per harness does not estimate within-harness stability or establish causal differences.

[Execution source b761d79](https://github.com/realTaki/memebench/tree/b761d7941d81838e8dcd68e4be5b26f11bd8c4b9), exact independent terminal receipt `5bb1931c1c7b7017040fb39dafe814e6a1780adaef261b00d1a1942c5cdc2bab`, ledger `436518b58ca9944128a55d58ec82899e0f17e1d24752adb872f0634c0b761976`, batch `bb75cb46bdfe073088123d1fa098820895a0da5d66f54fd28f2647b005dda386`. No new protocol or roster, no raw data published.
