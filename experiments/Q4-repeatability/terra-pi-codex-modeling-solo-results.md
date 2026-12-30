# Terra Medium · Pi and Codex · Modeling500 solo repetitions

The [prospective six-slot plan](terra-pi-codex-modeling-solo-plan.md) is separate from both the completed [Terra Simple solo triplet](terra-simple-modeling-solo-results.md) and the earlier Luna peer-loaded Q4 repetitions. Each run has an independent fit, one native Agent and one physical MCP, identical full evidence, official V2 seed-42 chronological 500 cases, prompt and frozen persistent provider-block STOP policy. The earlier full-core runs are not repeats in this cohort.

**Verified 6/6:** all three Pi and all three Codex repetitions complete. Both harnesses have independently verified three-repeat estimates.

| Metric | Pi R1 | Codex R1 | Pi R2 | Codex R2 | Pi R3 | Codex R3 | Fixed all-follow |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Scored / followed | 500 / 265 | 500 / 178 | 500 / 370 | 500 / 487 | 500 / 394 | 500 / 435 | 500 / 500 |
| Follow rate | 53.0% | 35.6% | 74.0% | 97.4% | 78.8% | 87.0% | 100% |
| Gross capital | $546.80 | $315.51 | $816.22 | $1,035.40 | $856.44 | $949.19 | $1,054.72 |
| Net P&L | **+$68.22** | **+$76.25** | **+$79.45** | **+$72.28** | **+$96.70** | **+$83.91** | +$67.33 |
| ROI | 12.48% | 24.17% | 9.73% | 6.98% | 11.29% | 8.84% | 6.38% |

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


## Pi R2 verified terminal and matched pair

Pi R2 finished naturally at 06:20:13 UTC on 2026-12-30 (coordinator exit 0 and END0). Exact native scorer and independent V2 ledger replay agree on all 500 accepted ordinals and full score: 370 follows, +$79.45 P&L. Actual fit 17.245 s; live 10,116.704 s (20.233 s/task); total 20.268 s/task. No peer, provider block, error or missing terminal response was observed.

| Measured native Pi quantity | R1 | R2 |
| --- | ---: | ---: |
| Completed native Terra responses | 38 | 2,028 |
| Input tokens | 443,414 | 485,545,978 |
| Cached input tokens | 422,372 | 484,581,435 |
| Uncached input tokens | 21,042 | 964,543 |
| Output tokens | 4,845 | 142,844 |
| Input + output/task (cache hit) | 896.518 (95.25455%) | 971,377.644 (99.80135%) |
| Uncached input/task | 42.084 | 1,929.086 |
| Output/task | 9.690 | 285.688 |

R2's four separately retained HTTP200 records are not its complete request counter. Its native tool trace reached the instrumentation cap (235 paired Bash records), and compaction counts are uninstrumented. The independent sessions exhibited distinct native tool and token behavior without experimental steering; neither estimates subscription cost.

**R1/R2 pair on exactly the same 500 ordered source cases:** 387 agreements (77.4%), 113 disagreements (22.6%). Both follow 261, both skip 126, R1-only follow 4, R2-only follow 109. Marginal follow rate rises from 53.0% to 74.0% (+21 pp). Follow Jaccard 0.697861, Cohen's κ 0.534596. R2 net P&L exceeds R1 by $11.23. These are two-repetition matched descriptive outcomes only; R3 remains necessary for a three-way estimate. No causal attribution to the observed tool strategies or token volume.

[Execution source fa03068](https://github.com/realTaki/memebench/tree/fa03068f3c16ebcc108fbfcee75ebb39bfda262e), terminal receipt `92cbdff7bf9a324962f380f92af1ca88a2edccec3a13b29682f9cc20de398ef6`, ledger `d57aa97baa40f5964865d9f02ba0d97a3b2523c731bb658386f41767ccb5ea97`, batch `fe8e749c838d5292018f7cc01a519ad1d9eca8f5b9a38fdb9512875ba9d11879`. Existing R1 ledgers/receipts independently rehashed and identical. Private case records retained, aggregate counts only published.


## Codex R2 verified terminal and matched pair

Codex R2 finished naturally at 07:46:07 UTC on 2026-12-30 (coordinator exit 0 and END0). The native scorer and independent official V2 ledger replay agree on each of 500 accepted cases: 487 follows, +$72.28 P&L. Actual fit 556.948 s; live 4,180.782 s (8.362 s/task); total 9.475 s/task. One native SDK turn requested and completed, requested Terra identity verified; returned identity and internal HTTP/compaction counters are uninstrumented. Web search disabled and unobserved; no native failure, interruption or provider block observed, no peer overlap. Retained tool trace capped at 222 command pairs, not the total operation count.

| Measured native Codex SDK quantity | R1 | R2 |
| --- | ---: | ---: |
| Complete SDK turns | 1 | 1 |
| Input tokens | 10,798,600 | 12,479,737 |
| Cached input tokens | 10,742,956 | 12,429,245 |
| Uncached input tokens | 55,644 | 50,492 |
| Output tokens | 14,615 | 17,913 |
| Input + output/task (cache hit) | 21,626.430 (99.48471%) | 24,995.300 (99.59541%) |
| Uncached input/task | 111.288 | 100.984 |
| Output/task | 29.230 | 35.826 |

**R1/R2 pair on exactly the same 500 ordered cases:** 191 agreements (38.2%), 309 disagreements (61.8%). All 178 R1 follows were also followed in R2; 13 shared skips, zero R1-only follows, 309 R2-only follows. Marginal follow rate 35.6% → 97.4% (+61.8 pp); chance agreement from the observed margins 36.3488%; Cohen's κ 0.029084; follow Jaccard 0.365503. Mean of follow/skip conditional concordance using both rounds as reference is 60.1469% (not external accuracy). R2 net P&L was $3.97 lower despite far higher capital. R3 is pending; these are two-repeat observed statistics, not a final stability measure or causal claim.

[Execution source c1db948](https://github.com/realTaki/memebench/tree/c1db948fab411aae9cdde1298ce31fd0f9227256), exact terminal receipt `e47c77a78d12ef5b5036199a6741c0c599277289e226f4b303184d5d07290dc9`, ledger `7293c5332a37c7bdeeb345fa1e8805b180e4e44e39b4de648d792f8d82864f2e`, batch `1faf4242054a15a117c099c3b15fa4058926665cdc45f7b7a3da34d4e07528df`. Prior R1 ledger/receipt independently rehashed and identical. Raw case identities and native transcripts remain private.


## Pi R3 and completed three-repeat triplet

Pi R3 exited naturally at 10:32:56 UTC on 2026-12-30 (coordinator exit 0 and END0). Exact native scorer and independent V2 ledger replay agree on all 500 accepted cases: 394 follows, +$96.70 P&L. Fit 16.740 s; live 9,329.865 s (18.660 s/task); total 18.693 s/task. All 2,003 completed native response records explicitly identify Terra; 611 separately retained HTTP200 records are not the complete HTTP request count. No provider fault/block, missing terminal or peer observed. Tool trace capped at 260 Bash pairs plus read/write; compaction counter uninstrumented.

| Native Pi measurements | R1 | R2 | R3 |
| --- | ---: | ---: | ---: |
| Input tokens | 443,414 | 485,545,978 | 444,770,601 |
| Cached input tokens | 422,372 | 484,581,435 | 444,328,664 |
| Uncached input tokens | 21,042 | 964,543 | 441,937 |
| Output tokens | 4,845 | 142,844 | 74,882 |
| Input + output/task (cache hit) | 896.518 (95.25455%) | 971,377.644 (99.80135%) | 889,690.966 (99.90064%) |
| Uncached input/task | 42.084 | 1,929.086 | 883.874 |
| Output/task | 9.690 | 285.688 | 149.764 |
| Live seconds/task | 8.192 | 20.233 | 18.660 |
| Fit + live seconds/task | 8.243 | 20.268 | 18.693 |

**All three agree on 359/500 (71.8%)**, including 260 shared follows and 99 shared skips; 141 source cases differ at least once. Same native source roster and official score for every repetition, with distinct physical Agents/MCP instances. Prior 36 artifact hashes independently reverified.

| Pair | Agreement | First-only follow | Second-only follow | Follow change | Cohen's κ |
| --- | ---: | ---: | ---: | ---: | ---: |
| R1/R2 | 387/500 (77.4%) | 4 | 109 | +21.0 pp | .53460 |
| R1/R3 | 365/500 (73.0%) | 3 | 132 | +25.8 pp | .44067 |
| R2/R3 | 466/500 (93.2%) | 5 | 29 | +4.8 pp | .81203 |

Pi mean net P&L **+$81.46**, population SD $11.71, range $68.22–$96.70. Mean follow rate 68.6% (population SD 11.20 pp), mean ROI 11.17% (population SD 1.12 pp). All three exceed the same all-follow $67.33. The R1 native tool strategy and token volume differ substantially from R2/R3; no causal attribution is made. Actual source-ordered disagreement has longest run 4 (1,000 count-preserving permutations, seed 42: 95th percentile 6, upper-tail p=.907) and lag-one Pearson −.038 (upper-tail p=.810), so this observed triplet does not show excess contiguous disagreement. Descriptive only, not a test of causal memory effects.

[Execution source d779c1c](https://github.com/realTaki/memebench/tree/d779c1c35062ab8a569ded1361d3749881c8c401), exact terminal receipt `763eafd1713c52e44eb4325e2c0fc44e4a5e8447ebb0edf1ceaaeb6315b78e92`, ledger `0e99a7a437914cd39e6cc987663957282f39a0ac0be311dff0605518cc33f7a3`, batch `d51dcd1375e63621823bd9469311b1f9effe7c1fdcb26ae452b6ce4174a04add`. Aggregate joint counts, case-group counterfactual economics, prior receipt hashes, pair concordance and chronology are in the [machine-readable report](terra-pi-codex-modeling-solo-results.json) with no private sequence/IDs.


## Codex R3 and completed three-repeat triplet

Codex R3 exited naturally at 11:50:06 UTC on 2026-12-30 (coordinator exit 0 and END0). Exact native scorer and independent V2 replay agree on all 500 accepted ordered cases: 435 follows, +$83.91 P&L. Fit 111.088 s; live 4,332.454 s; no peer, observed native failure/block or interruption; one native SDK turn requested and completed, requested Terra identity verified, returned model and internal HTTP/compaction counts uninstrumented. Web search disabled and unobserved. Retained tool trace contains 223 paired command records and its instrumentation limit.

| Native Codex measurement | R1 | R2 | R3 |
| --- | ---: | ---: | ---: |
| Input tokens | 10,798,600 | 12,479,737 | 4,114,315 |
| Cached input tokens | 10,742,956 | 12,429,245 | 4,075,634 |
| Uncached input tokens | 55,644 | 50,492 | 38,681 |
| Output tokens | 14,615 | 17,913 | 9,542 |
| Input + output/task (cache hit) | 21,626.430 (99.48471%) | 24,995.300 (99.59541%) | 8,247.714 (99.05984%) |
| Uncached input/task | 111.288 | 100.984 | 77.362 |
| Output/task | 29.230 | 35.826 | 19.084 |
| Live seconds/task | 9.350 | 8.362 | 8.665 |
| Fit + live seconds/task | 10.175 | 9.475 | 8.887 |

**All three agree 188/500 (37.6%)**: 176 all follow, 12 all skip, 312 differ at least once. The exact 54/54 artifact hashes across all three source-native receipts verified; same source coordinates, distinct physical Agent/MCP IDs.

| Pair | Agreement | First-only follow | Second-only follow | Follow change | Cohen’s κ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R1/R2 | 191/500 (38.2%) | 0 | 309 | +61.8 pp | 0.02908 |
| R1/R3 | 239/500 (47.8%) | 2 | 259 | +51.4 pp | 0.13941 |
| R2/R3 | 446/500 (89.2%) | 53 | 1 | -10.4 pp | 0.27633 |

Mean net P&L **+$77.48**, population SD $4.83; range +$72.28–+$83.91. Mean follow 73.3% (SD 27.02 pp) and ROI 13.33% (SD 7.70 pp). Every repeat exceeds the same fixed all-follow +$67.33 despite weak action agreement. Actual source-order disagreement longest run 10 (count-preserving permutation 95th percentile 17, upper-tail p=0.856); lag-one +0.034 (upper-tail p=0.236). Descriptive only.

[Execution source 7d96988](https://github.com/realTaki/memebench/tree/7d9698861092448bfcebf06ea279d2e4b2afaf0e), exact terminal receipt `6da5b294f0893a2c97be0fbc1bf88d5bdd5020e696ee38ba7fbbf1e02b8bd057`, ledger `714e00fd4159ccdff2bf69f802e058ce5f13d15ea61a3005d045645bd60fddb1`, batch `bfcfc5e9a834bb150c746dfeb6b8c12b59fc74a7ca686f4363900ed38a48f54a`.

## Cross-harness comparison (descriptive, not pooled)

| Modeling500 harness | Terra Medium, solo | Luna Medium, historical Q4 |
| --- | ---: | ---: |
| Simple | 93.2% (466/500) | 68.8% (344/500) |
| Pi | 71.8% (359/500) | 45.8% (229/500) |
| Codex | 37.6% (188/500) | 53.6% (268/500) |

These are all-three matched decision agreement rates, not accuracy. All Terra groups used one independent Agent and physical MCP, while the earlier Luna Q4 groups historically had peer load and Simple includes mixed provider-block policy. Terra is not uniformly more stable across the three harnesses; the observed Codex result is particularly sensitive to follow marginal shifts. Preserve all Luna measurements, and do not infer a causal model effect from these cross-condition comparisons.
