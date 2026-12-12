# MEMEBench: historical trades and wallet activity

MEMEBench asks whether a source wallet's observed first buy will close profitably. Coin, Wallet, and Timing roles receive only evidence available at that decision through role-bound MCP tools. A separate evaluator holds the outcomes. The evaluator reports cumulative historical replay investment, profit/loss and ROI. These are research metrics, not live trading results or recommendations.

- **Modern MEMEBench:** [task and reference agent](tasks/copy_trading/README.md). Use the built-in agent or bring a model or MCP-compatible harness.
- **Original format:** [paper-style roles and tools](tasks/copy_trading_original/README.md). Input reconstruction does not establish original-paper case membership, labels, or splits. See [the provenance requirements](docs/author-paper-samples.md).
- **Contribute a run:** Start with a small common blind subset and a pinned protocol. A full sweep is optional. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [comparison contract](docs/benchmark-comparison.md).

**Data access:** New contributions target [Kaggle](https://www.kaggle.com/datasets/takiwang/meme-bench) version **9** with [verified issuance identities](tasks/copy_trading/README.md#release-check). If that version is unavailable, use the synthetic example below. Version 8 is for archival reproductions at their original commit. See [citation guidance and data-release gates](docs/data-release.md).

## Quickstart: no dataset or account

```sh
python3 -m pip install -r tasks/copy_trading/agent/requirements-mcp.txt pyarrow
python3 -m tasks.copy_trading.synthetic_example
```

This [synthetic example](tasks/copy_trading/agent/README.md#try-one-case-offline) exercises the three role-bound MCP connections, the coordinating agent, and the separate scorer using a scripted model. It downloads no benchmark data, makes no model requests, and is not a benchmark result.

## Run with authorized benchmark data

On Kaggle, [import the Kaggle Kit](kaggle-kit/) to preview the mounted paper queue, run one Simple arm and export an aggregate result.

For a local download from the code checkout:

```sh
python3 -m pip install 'kaggle>=2.2.5' pyarrow
python3 tasks/download_datasets.py --version 9 --dry-run
python3 tasks/download_datasets.py --version 9
```

The script downloads the canonical files from [`takiwang/meme-bench`](https://www.kaggle.com/datasets/takiwang/meme-bench) into this checkout's `datasets/`. If Kaggle asks for authentication, [configure the Kaggle CLI](https://github.com/Kaggle/kaggle-cli#authentication) first. Specify `--version N` to pin a release for a reproducible run, or `--dest /path/to/data` to keep data elsewhere. The dry run checks the version's file list without transferring the dataset. Older Kaggle versions do not contain the canonical tables and are rejected before the large download. Existing local data is not overwritten. Allow the disk space reported by the dry run.

Use the dataset directory in the chosen task's trusted MCP launcher, or pass the custom directory selected with `--dest`. Mount the dataset only on the trusted server, not the agent. No Python module is loaded from the downloaded dataset. For an already mounted compatible Kaggle dataset, pass its mount path directly and skip the download.

## Benchmark results and research experiments

- [`benchmarks/`](benchmarks/) is the official benchmark release: comparable
  scores and rankings, plus the runnable code and configuration for each entry.
  The [Batch01 archive](benchmarks/README.md#batch01-archive) preserves the earlier MCP pilot.
- [`experiments/`](experiments/) contains the paper's research questions:
  controlled comparisons, ablation settings and aggregate results. These
  experiment tables do not enter the official ranking.
- `processing/` is local, ignored working space for development, logs and
  reproducibility evidence.

## Dataset layout

| Path | Contents |
| --- | --- |
| `datasets/trading/trading.parquet` | Local source of truth: 590,166,567 swaps, stored once in global (block timestamp, swap ID) order. |
| `datasets/trading/coin.index` | Token address → ordered row positions, indexing both swap legs without double-counting a same-token swap. |
| `datasets/trading/trader.index` | Trader address → ordered row positions in that same Parquet. |
| `datasets/tokens/tokens.parquet` | Token metadata, ordered by token address. |
| `datasets/launches/launches.parquet` | Token launches, ordered by launch time and token address. |
| `datasets/replies/replies.parquet` | Replies grouped by token and sorted within each token by reply time and ID. Enriched releases distinguish the nullable Decisions tag and Bot probability from the Responses Bot tag; older snapshots use `is_bot_comment`. |
| `datasets/transfers/transfers.parquet` | Transfers ordered on disk by token, block timestamp, and transfer ID. The query tool also handles older exports. |
| `datasets/tasks/copy_trading/copy_trading.parquet` | One task table ordered globally by first-buy time and sample ID; includes the paper-cohort flag and evaluator-only outcome columns. |
| `tasks/copy_trading/` | [Modern task](tasks/copy_trading/README.md): three roles with bounded MEMEBench query tools. |
| `tasks/copy_trading_original/` | [Original-format task](tasks/copy_trading_original/README.md): the paper's three roles, paper-format input fields, and a separate bound tool. |

Trading keeps 13 projected source fields, including the USD value of each swap leg. The two original verification flags are not included in the projected trades; they remain in Kaggle version 1. Wallet and token trade history return `dex` as an observed venue signal. The duplicate `onchain_uri` was removed from token metadata; `uri` is retained. The private curated reply table retains usernames but omits profile images. Launch cohort tags are retained; the launch-level Boolean is derived from the tags. Retained launch, reply and transfer fields keep their original values. For a direct local scan read only `datasets/trading/trading.parquet`. Do not combine it with any historical copies. On unchanged Kaggle V6 use its original trading shards and `datasets/trading_by_wallet/` instead; the reader also recognizes the former split `by_coin/` + `by_wallet/` layout when no canonical artifacts are present. Incomplete canonical data or mismatched indexes raise an error rather than silently falling back.

## Run the task

Choose the [modern task](tasks/copy_trading/README.md) to give the agent sample-bound query tools, or the [original-paper task](tasks/copy_trading_original/README.md) to give it the paper's pre-shaped inputs via one role-specific tool. Both use the same canonical dataset, with task-local trusted evaluators. Register only the chosen task's tools, and keep labels and unrestricted history out of the model session.

Code and dataset artifacts are distributed separately. See [licensing and attribution](LICENSING.md). The optional label recipes live only beside the Kaggle replies table; download them with `--with-recipes` if present. The downloader does not execute them. Do not add private data, processing scripts, internal tests, or run artifacts to Git.

### Derived fields

Comment Bot is the only model-generated semantic label in the current dataset layout. The older MiniMax annotation files are earlier variants of the same label. Other derived fields are separate: the approximate paper mint-cohort flag on the decision table does not establish original-paper row membership, and evaluator-only `profitable`, `outcome`, and `net_swap_cashflow_usd` in `tasks/copy_trading/copy_trading.parquet` come from trading outcomes. Token metadata quality flags come from collection; they are not model labels. Graduation uses observed event time, and bundle/sniper/bump tools calculate signals from the visible prefix rather than reading additional pre-labeled columns.

### Comment Bot label provenance

The paper-reproduction labels are model predictions based on the [CopyTrading paper's published prompt and its examples](https://github.com/lyc0603/meme/blob/56788d3c871eedd156a0a3983254717cbee90222/environ/prompt.py#L8-L121). They reproduce a feature of the paper; they are not verified accounts or an endorsement of the detection method. A cache-compatible rendition may restate the same instructions while retaining all original examples. Such a rendition is reported as an expanded prompt, not a verbatim one; the serving model and exact prompt version should accompany the labels. This is separate from MEMEBench's query rule, which flags a coin when at least three such comments are visible strictly before the cutoff.

**Taki's alternative hypothesis (not used for the paper-reproduction labels):** consider what the poster is trying to gain. On pump.fun, Taki would not normally treat a negative comment as Bot evidence. A competing coin with the same name trying to divert attention is one plausible exception, and requires evidence of that rivalry and redirection. This is a proposed motive-based approach, not an implementation or a validation claim.

## License and citation

Original repository code is licensed under [Apache 2.0](LICENSE). Vendored material retains its own notices and license terms. The license does not license the underlying data. If you use MEMEBench, cite [Taki Wang and the MEMEBench Contributors](CITATION.cff), give the code revision, and identify the exact dataset version when reporting data-based results.
