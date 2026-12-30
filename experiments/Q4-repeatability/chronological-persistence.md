# Q4 · Chronological persistence of repeat disagreement

**Descriptive analysis of original sealed ledgers; no new inference or primary-score change.** The motivating question is whether the persistent Modeling session creates blocks of repeat disagreement, beyond the amount of disagreement itself. We bind the original three ledgers in each of seven existing cohorts to published SHA-256 receipts and their exact common roster. All Modeling groups retain the same actual 500 chronological native signals. For the 200-case ZeroShot groups, we instead sort the exact V1 source rows by first-buy timestamp and block, because native issue order is randomized. There were no timestamp/block ties in these cohorts. ZeroShot chronology is a market-time comparison, not a persistent participant trajectory.

![Aggregate chronology comparison](chronological-persistence.svg)

A disagreement is a case on which the three **scored actions** are not all equal. The original answer/timeout/provider-block distinctions remain recorded separately; this does not assert a no-answer is a deliberate skip. For each group, a fixed seed 42 creates 1,000 permutations of its chronological binary disagreement sequence, preserving the number of disagreement cases. The following table reports the longest consecutive disagreement run versus the permutation 95th percentile, actual number of disagreement runs, lag-one Pearson correlation, and its one-sided count-preserving Monte Carlo p-value.

| Cohort | Disagreement | Longest / null p95 | Disagreement runs | Lag 1 | Lag 1 p |
| --- | ---: | ---: | ---: | ---: | ---: |
| Luna Codex Modeling | 232/500 (46.4%) | 5 / 11 | 128 | -0.031 | 0.758 |
| Luna Codex ZeroShot | 79/200 (39.5%) | 6 / 7 | 46 | +0.034 | 0.287 |
| Luna Pi Modeling | 271/500 (54.2%) | 8 / 13 | 120 | +0.035 | 0.206 |
| Luna Pi ZeroShot | 49/200 (24.5%) | 3 / 5 | 37 | -0.002 | 0.548 |
| Luna Simple Modeling | 156/500 (31.2%) | 6 / 7 | 81 | +0.245 | 0.001 |
| Luna Simple ZeroShot | 76/200 (38.0%) | 5 / 7 | 45 | +0.042 | 0.261 |
| Terra Simple Modeling | 34/500 (6.8%) | 2 / 3 | 33 | -0.042 | 0.909 |

Luna Codex and Pi Modeling have frequent disagreement (232/500, 271/500), but neither exhibits longer consecutive disagreement runs or strong positive adjacent correlation than the simple permuted reference. Luna Simple Modeling does show positive adjacent correlation (+0.245; one-sided permutation p≈0.001), although its maximum run is not unusual. That Simple triplet is an explicitly **mixed-policy descriptive** comparison, not a qualified common-policy result. Terra Simple Modeling has only 34/500 disagreeing cases and little evidence of positive sequential persistence in this assay. None of the three Luna ZeroShot chronological groups shows a comparably strong positive lag-one signal.

These observations distinguish *overall reproducibility* from *temporal organization of disagreements*. The current data do not establish that persistent model state causes instability: source market regimes, task evidence/history, varying follow probabilities, different task cohort sizes/time ranges, and the original Luna peer-load versus Terra solo execution conditions may confound cross-group comparisons. The simple permutation null preserves the count, not case mix or within-market dependence. The displayed Monte Carlo p-values are descriptive, not a corrected multi-hypothesis confirmatory test. No post-hoc change-point selection was used. The official full-cohort P&L and agreement results remain unchanged.

[Source code](chronological_persistence.py) · [machine-readable scalar result](chronological-persistence.json). Only aggregate run-length and lag statistics plus existing source/ledger/roster hashes are published; no raw decision sequence, sample IDs, native transcript or source timestamps are exported.

Reproduce from verified retained private jobs and V1 task release using the existing Harbor Python environment with PyArrow (no model calls):

```sh
python experiments/Q4-repeatability/chronological_persistence.py \
  --jobs /private/harbor-jobs --zero-examples /private/v1/examples.parquet \
  --output /private/chronological-persistence.json --chart /private/chronological-persistence.svg
```
