# Terra Medium · Simple · Modeling500 solo repeatability

Separate prospective follow-up to Q4, registered in the [prelaunch queue](provider-block-v1-plan.md). Three fresh independently fit Modeling500 sessions use exactly the same Terra Medium profile, official V2 seed-42 chronological cases, full evidence, 1800-second fit and 15000-second live limits, original scoring and persistent provider-block STOP policy. Each runs solo on the same Toronto resource condition (one native Agent, one physical MCP); no extra ZeroShot peer. This is not a pooled Luna Q4 group.

**All three independently verified:** 1,500 genuine decisions, matched on the same 500 chronological signals. No peer load, provider block, timeout, unresolved failure, or missing final native response. The original 15 strict + 3 prospective Luna Q4 slots are unchanged.

## Full-cohort outcomes

| Metric | R1 | R2 | R3 | Fixed all-follow |
| --- | ---: | ---: | ---: | ---: |
| Scored / followed | 500 / 349 | 500 / 366 | 500 / 355 | 500 / 500 |
| Follow rate | 69.8% | 73.2% | 71.0% | 100% |
| Gross capital | $789.91 | $812.22 | $794.35 | $1,054.72 |
| Net P&L | **+$83.34** | **+$80.29** | **+$79.99** | +$67.33 |
| ROI | 10.55% | 9.89% | 10.07% | 6.38% |

All three runs exceeded the fixed all-follow reference in net P&L with less capital. Across the three independently fit sessions, mean net P&L was **+$81.21** (range +$79.99–+$83.34; population SD $1.51), mean ROI 10.17% (range 9.89%–10.55%; population SD 0.28 percentage points), mean follow rate 71.33% (range 69.8%–73.2%; population SD 1.41 percentage points). These are observed three-repeat statistics, not a confidence interval or future-trading claim.

## Matched decision consistency

**466/500 (93.2%)** of decisions agree across all three runs: 337 always-followed, 129 always-skipped, and 34 changed at least once. Pairwise consistency:

| Repetitions | Same outcome | Both follow | Both skip | First only | Second only | Follow Jaccard | Cohen's κ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| R1/R2 | 475 (95.0%) | 345 | 130 | 4 | 21 | 93.24% | 0.87749 |
| R1/R3 | 472 (94.4%) | 338 | 134 | 11 | 17 | 92.35% | 0.86566 |
| R2/R3 | 485 (97.0%) | 353 | 132 | 13 | 2 | 95.92% | 0.92548 |

The primary scores retain all 500 cases. The common group of 337 followed in all three had +$84.15 counterfactual all-follow P&L on those cases alone; differing groups reconcile exactly to the individual full-cohort totals. This is a descriptive matched-case decomposition, not a causal or out-of-sample conclusion.

## Native measurements

| Measured quantity | R1 | R2 | R3 |
| --- | ---: | ---: | ---: |
| Fit seconds | 21.892 | 13.508 | 47.811 |
| Live seconds | 10,357.237 | 10,340.445 | 10,621.185 |
| Fit + live seconds | 10,379.129 | 10,353.952 | 10,668.995 |
| Live seconds/task (answer time) | 20.714 | 20.681 | 21.242 |
| Fit + live seconds/task (total) | 20.758 | 20.708 | 21.338 |
| Exact Terra HTTP200 terminals | 1,996/1,996 | 1,995/1,995 | 2,015/2,015 |
| Input tokens | 419,489,530 | 488,688,096 | 495,913,929 |
| Cached input tokens | 418,402,410 | 488,200,529 | 495,414,221 |
| Uncached input tokens | 1,087,120 | 487,567 | 499,708 |
| Output tokens | 70,751 | 70,938 | 74,520 |
| Input + output tokens/task (cache hit) | 839,120.562 (99.74085%) | 977,518.068 (99.90023%) | 991,976.898 (99.89923%) |
| Uncached input tokens/task | 2,174.240 | 975.134 | 999.416 |
| Output tokens/task | 141.502 | 141.876 | 149.040 |
| Native cache-token hit | 99.74085% | 99.90023% | 99.89923% |
| Native context compactions | 1 | 0 | 1 |

Native reported input already includes cached input; input + output does not double-count cached tokens. The denominator is 500 actually accepted cases per run; usage is measured native telemetry, not a subscription charge. Timings exclude setup/verifier.

The native context window is 500,000 tokens with a 16,384 reserve. R1 compacted after 405 accepted submissions (estimated length 484,114 → 34,187; resumed actual input 8,783; summary 20.299 seconds). R2 reached 481,585 measured input tokens without compaction. R3 compacted after 497 submissions (estimated 484,311 → 33,932; resumed actual input 7,995; summary 16.815 seconds). Only three decisions remained after the R3 compaction, so a symmetric 20-before/20-after comparison is not possible. No causal attribution is made to context compaction, cache, or native timing.

Each run used a newly provisioned physical MCP (2 CPUs / 8 GiB), a single persistent native Agent (1 CPU / 6 GiB), aarch64 Neoverse-N1 with four logical CPUs and no swap; all three physical MCPs, Agents and logical sessions are distinct, with no benchmark peer overlap. Native actual start → finish UTC on 2026-12-28: R1 12:36:52.906419 → 15:30:09.466619; R2 15:34:20.702872 → 18:27:11.057017; R3 18:33:58.531584 → 21:32:06.077537. All three exited naturally and their coordinators recorded COMPLETE/END0.

## Provenance

Execution source [R1 d1c81d8](https://github.com/realTaki/memebench/tree/d1c81d81c03382a2649911bef0ec589f62c11345), [R2 b5770b4](https://github.com/realTaki/memebench/tree/b5770b4fe37246c13545be6aab7f6a943f71bbed), [R3 4df81df](https://github.com/realTaki/memebench/tree/4df81df7ed677eb15444aca81c58fc5c0e75e921). The intervening source differences are reports/site only; all 26 frozen identity fields match, including byte-identical executable source signatures, native images, profile, V2 ordered roster, instruction, server-owned admission, original clocks, resource limits and full progressive history policy. All 24 prior R1/R2 artifact digests matched the original independent receipts when R3 was reviewed.

Independent SHA-256 receipts: R1 `7d7241f747e47c332904334140fb570f329cb1a2a2d2ca1dcb55b1537ab1abcf`; R2 `1d8c96e9ecbd1986a35bebbe844b54b0462b6bb0188c9c2c83dff42951e076d1`; R3 `d9781d3f35f14fad1af36f1b8f684ea99b26c505a3f1215b874d869bb16f0e48`; full triplet `f3216eab4e6288e6fb9aa884de0d089b9e67e89608f515dac15fa8215ae42fb8`. The [machine-readable report](terra-simple-modeling-solo-results.json) records full-precision metrics, matched aggregate groups, prelaunch and native artifact digests. Raw case IDs and private transcript contents are not exported.
