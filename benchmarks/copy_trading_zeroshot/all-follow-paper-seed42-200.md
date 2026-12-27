# Copy Trading ZeroShot: all-follow baseline (seed 42, paper sample, 200)

The deterministic policy follows every issued signal. This is a fixed economic
reference for agent results on the **same roster**, not a model/Harness score.
It uses the existing V1 evaluator and makes zero model requests.

| Scored | Followed | Gross buy (USD) | Realized P&L (USD) | ROI | Profit / loss / flat |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 200 | 200 | 402.46 | +29.17 | 7.25% | 92 / 106 / 2 |

The [machine-readable receipt](all-follow-paper-seed42-200.json) contains
unrounded values and the release and source hashes.

## Independent current-cohort verification

The [completed Luna Simple full-control report](native-direct-pnl-v5-luna-simple-seed42-200.md) independently reports the exact same all-follow metrics. A current-source offline replay read all 200 server-admitted sample IDs (41 selected row groups from task V1) using `replay_metrics`; the full ordered roster and scoring-label SHA-256 both matched the original receipt, as did every unrounded metric and win/loss/flat count. The immutable baseline JSON is retained unchanged for the hash-bound sensitivity proof. Its historical comparison source remains available in [the pinned Git tree](https://github.com/realTaki/memebench/blob/9f234d902198f9f4e53b69004984886801870469/benchmarks/copy_trading_zeroshot/simple-agent%2BGPT-6-Luna-Medium/v9-paper-seed42-200/results.jsonl).

## Reproduction

- Dataset: `takiwang/memebench/1` and `takiwang/memebench-copytrading-task/1`;
  verified using the existing release checker.
- Ordered roster SHA-256: `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`
  (lowercase hex sample IDs, LF after each).
- Ordered reconciled scoring-label SHA-256: `42d4f67eeed56c3f68dfa87ab59e92fb08cce738076fe9d936bd6421a3dda60c`.
- Source examples parquet SHA-256: `7a8e02596c09e2989d666a118278f108ce6057524d03fd4ae38c126fa217ef2e`.
- Existing scorer: [`replay_metrics`](../../tasks/copy_trading_zeroshot/score_run.py),
  with a True decision for each of the 200 verified source rows. Each copied
  transaction path is normalized by the first buy amount; invested is
  gross buy / first buy and P&L is net swap cashflow / first buy. ROI is
  100 × sum(P&L) / sum(invested). Profit/loss/flat denote strictly
  positive/negative/zero case P&L.

Only aggregate outcomes and commitments are published in this baseline;
per-case labels and private roster coordinates are not included.
