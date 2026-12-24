# Copy Trading Modeling: all-follow baseline (seed 42, paper sample, 200)

The deterministic policy follows every issued signal. This is a fixed economic
reference for agent results on the **same roster**, not a model/Harness score.
It uses the existing V1 evaluator and makes zero model requests.

| Scored | Followed | Gross buy (USD) | Realized P&L (USD) | ROI | Profit / loss / flat |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 200 | 200 | 333.83 | +53.49 | 16.02% | 100 / 99 / 1 |

The [machine-readable receipt](all-follow-paper-seed42-200.json) contains
unrounded values and the release and source hashes.

## Split

The seeded cutoff is `2024-10-17T14:43:57.963000+00:00`. The 200 post-cutoff
paper-sample signals are evaluated in chronological order, not drawn from
the ZeroShot roster. The all-follow policy has no fitting step; it is the
economic reference for the Modeling cohort, including benefit of trading all signals.

## Reproduction

- Dataset: `takiwang/memebench/1` and `takiwang/memebench-copytrading-task/1`;
  verified using the existing release checker.
- Ordered roster SHA-256: `8e47e6f32f31feaaa30f285ad1322a2263e11f29ebb33689490d204d6cce24f2`
  (concatenated 16-byte opaque sample IDs).
- Ordered reconciled scoring-label SHA-256: `37036b1d26ea8f56f925b5d1612dcb2d5f91725c753d9af0bee2cfdf60814c75`.
- Source examples parquet SHA-256: `7a8e02596c09e2989d666a118278f108ce6057524d03fd4ae38c126fa217ef2e`.
- Existing scorer: [`replay_metrics`](../../tasks/copy_trading_zeroshot/score_run.py),
  with a True decision for each of the 200 verified source rows. Each copied
  transaction path is normalized by the first buy amount; invested is
  gross buy / first buy and P&L is net swap cashflow / first buy. ROI is
  100 × sum(P&L) / sum(invested). Profit/loss/flat denote strictly
  positive/negative/zero case P&L.

Only aggregate outcomes and commitments are published in this baseline;
per-case labels and private roster coordinates are not included.
