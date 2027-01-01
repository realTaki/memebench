# Terra ZeroShot: descriptive repeatability, three observations per Harness

This is the completed full-evidence Terra Medium ZeroShot study, not the
separate formal Terra Modeling500 solo-performance experiment. For each
Harness, the earlier accepted main-board Core counts as the first observation;
only R2 and R3 were newly executed. All nine native ledgers contain the same
ordered 200-case V1 cohort (seed 42), without trimming, and were independently
replayed from the original Parquet. All nine runs answered all 200 cases;
observed timeout and provider-blocked nonanswer counts are zero.

The [aggregate report](terra-zeroshot-descriptive-stability.json) binds the
[accepted registry](terra-zeroshot-descriptive-registry.json), the nine
source reports/native ledger and plan digests, and new qualification and
terminal receipts. Historical Core plans record shared MCP topology; the later
runs each owned their own MCP and preserve actual overlapping peer intervals.
The historical plans did not have the later explicit provider-block policy.
These are comparable fixed-sample descriptive decisions, **not** an assertion
of controlled timing or generalization to other market samples.

| Harness | Core / R2 / R3 follows | Core / R2 / R3 P&L | Mean follows | Mean P&L | Mean ROI |
|---|---|---|---:|---:|---:|
| Simple | 95 / 107 / 98 | $33.55 / $23.27 / $36.06 | 100 | $30.96 | 15.81% |
| Pi | 117 / 113 / 113 | $30.96 / $36.40 / $26.38 | 114.33 | $31.25 | 12.94% |
| Codex | 111 / 113 / 111 | $24.30 / $26.05 / $27.22 | 111.67 | $25.85 | 10.69% |

Means are equal-weighted over the three completed runs, with ROI averaged over
defined per-run ROI; no pooled ratio is substituted for mean ROI.

| Harness | Core–R2 flips (agreement) | Core–R3 flips (agreement) | R2–R3 flips (agreement) | 0 / 1 / 2 / 3 follows per case | Unanimous |
|---|---|---|---|---|---:|
| Simple | 26 (87%) | 21 (89.5%) | 23 (88.5%) | 81 / 22 / 13 / 84 | 82.5% |
| Pi | 14 (93%) | 18 (91%) | 22 (89%) | 73 / 11 / 16 / 100 | 86.5% |
| Codex | 18 (91%) | 28 (86%) | 18 (91%) | 72 / 17 / 15 / 96 | 84.0% |

The three pairwise comparisons preserve both flip directions and the 0/1/2/3
bins count the number of runs that chose to follow each case. Unanimous counts
the cases all three skipped or all three followed. Variability is a descriptive
measure of these actual decisions, not a p-value.

To reproduce the aggregate report on the authoritative native checkout with
the retained private run artifacts, from the repository root:

```bash
processing/runtime/benchmark-python/bin/python experiments/Q4-repeatability/terra_zeroshot_descriptive_stability.py
```

The script is read-only and defaults to requiring all three complete triplets.
It checks the actual source receipts and native plan/ledger hashes, independently
replays the original Parquet, and emits no individual sample identifiers or raw
logs. It performs no inference.
