# Copy Trading Modeling: all-follow baseline (seed 42, paper sample, 500)

The deterministic reference follows every issued signal in the new independent chronological 500-case Modeling cohort. It uses the same V1 evaluator, not a Model/Harness run, and makes zero model requests.

| Scored | Followed | Gross buy (USD) | Realized P&L (USD) | ROI | Profit / loss / flat |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 500 | 500 | 1,054.72 | +67.33 | 6.38% | 227 / 265 / 8 |

The [machine-readable receipt](all-follow-paper-seed42-500.json) contains unrounded totals. This reference is only for the new 500-case cohort, not a comparison with the previous 200-case Modeling or ZeroShot cohorts.

- Dataset: `takiwang/memebench/1` and `takiwang/memebench-copytrading-task/1`; chronological seed 42, paper sample, cutoff `2024-10-17T14:43:57.963Z`.
- Ordered identity SHA-256: `838d3bfd6e380f1379152c2a9aa3c8d6a2a74a581809311f6f5fc67f5a5876a5`; roster SHA-256: `4a81adf3a6ecc8d3921a94d666d0777c1a248d8f3f46e72b0d421cd18891f5a5`.
- Canonical replay source: [fc3f69d](https://github.com/realTaki/memebench/tree/fc3f69d6b56ad498dfe410519901317f9a23e805), [replay scorer](../../tasks/copy_trading_zeroshot/score_run.py). Each copied transaction path is normalized by the first buy amount. ROI is 100 × sum(realized P&L) / sum(gross invested capital). The policy requires no fitting or Agent execution.

Only aggregate outcomes and commitments are published; individual case labels and private session/roster data are not included.
