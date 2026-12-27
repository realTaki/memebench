# Copy Trading Modeling: V2-admitted all-follow baseline (seed 42, 500)

Deterministic offline all-follow replay on the actual server-admitted current 500-case cohort. No participant or model request.

| Scored | Followed | Gross buy (USD) | Realized P&L (USD) | ROI | Profit / loss / flat |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 500 | 500 | 1,054.72 | +67.33 | 6.38% | 227 / 265 / 8 |

The [V2-bound receipt](all-follow-paper-seed42-500-v2.json) preserves unrounded totals and exact source commitments. Independently verified all 500 admitted sample identities, chronology, economic scoring fields and paper eligibility against the original V1 rows. Canonical replay returns identical unrounded metrics. The [original V1 N500 equivalence receipt](https://github.com/realTaki/memebench/blob/9f234d902198f9f4e53b69004984886801870469/benchmarks/copy_trading_modeling/all-follow-paper-seed42-500.json) remains unchanged.

- Official V2 task release `takiwang/memebench-copytrading-task/2`, shared data `takiwang/memebench/1`. The [verified release receipt](https://github.com/realTaki/memebench/blob/eb9d40ba230a145dbc68583b16a49c53f34d23f5/docs/kaggle-task-metadata-v2/verification.json) records the full-download SHA-256 `4f367588460616b7f276da68ecbbdaa1fe8e46c8b282a2bd050093b1d97d7699`; the local submission artifact's size and canonical footer fingerprint were independently matched.
- Canonical source `eb9d40ba230a145dbc68583b16a49c53f34d23f5`, actual server admission `e78fecd10252509c67e5adc44235799a60c2f80a61cb6ad39b1f5b67a5d00940`, roster `8f75c57d8e2cf170ac8db89a36d520c585f7e65e29552738308184ec1d423021`, ordered identity `838d3bfd6e380f1379152c2a9aa3c8d6a2a74a581809311f6f5fc67f5a5876a5`.
- Seed 42, paper sample, cutoff `2024-10-17T14:43:57.963Z`; deterministic [replay scorer](https://github.com/realTaki/memebench/blob/eb9d40ba230a145dbc68583b16a49c53f34d23f5/tasks/copy_trading_zeroshot/score_run.py). This is only a horizontal economic reference, never a scored scatter point or a comparison with N200.

Only aggregate evidence and commitments are published.
