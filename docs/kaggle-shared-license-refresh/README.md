# MEMEBench historical trades and wallet activity

MEMEBench asks whether a source wallet's observed first buy will close profitably. Coin, Wallet, and Timing roles receive only evidence available at that decision through role-bound MCP tools. A separate evaluator holds the outcomes. The evaluator reports cumulative historical replay investment, profit/loss and ROI. Historical replay results do not predict future performance.

This is the private base data for [MEMEBench on Kaggle](https://www.kaggle.com/benchmarks/takiwang/memebench). It contains five historical tables, two row indexes and two optional annotation recipes. Evaluator examples and outcomes are excluded.

## Using this release

Mount `takiwang/memebench` version 1 as a read-only input to the trusted evaluator. Keep its directory structure intact. The two indexes refer to row positions in this exact trading table. Replacing or reordering the table invalidates them. Use the [project documentation](https://github.com/realTaki/memebench/tree/50b569a576366b49101eb8b0cac57b10589cd058) for the task design. This release supersedes the old dataset address and layout referenced in that revision.

| Path | Contents |
| --- | --- |
| `trading/trading.parquet` | 590,166,567 swaps, stored once in global (block timestamp, swap ID) order. |
| `trading/coin.index` | Token addresses map to ordered row positions, indexing both swap legs without double-counting a same-token swap. |
| `trading/trader.index` | Trader addresses map to ordered row positions in that same Parquet. |
| `tokens/tokens.parquet` | Token metadata, ordered by token address. |
| `launches/launches.parquet` | Token launches, ordered by launch time and token address. |
| `replies/replies.parquet` | Replies grouped by token and sorted within each token by reply time and ID. The Decisions and Responses columns contain model predictions. |
| `transfers/transfers.parquet` | Transfers ordered on disk by token, block timestamp, and transfer ID. The query tool also handles older exports. |
| `replies/repro_decisions.py` | Optional recipe for the Decisions annotation and Bot probability. |
| `replies/repro_responses.py` | Optional recipe for the Responses annotation. |

Both recipes make paid API calls if run with credentials. Reading the data and running the input checks require neither recipe. Keep raw history and reply text under evaluator control. Agents should receive only the authorized evidence available at the decision time.

## Citation and use

Cite Taki Wang and the MEMEBench Contributors, [the exact numbered MEMEBench dataset version](https://www.kaggle.com/datasets/takiwang/memebench), and the exact code revision used. See [data sources and terms](DATA_SOURCES.md) before reuse. The [CC BY 4.0 dataset license and separate software notices](LICENSE) cover MEMEBench’s original organization, curation, annotations, task construction and result compilation. Original project software remains Apache-2.0; source-specific rights and third-party notices remain in force. This documentation-only version does not change the data tables or access permissions.
