# MEMEBench: historical trades and wallet activity

**Distribution:** upload only `datasets/` to Kaggle. Publish the documented query API (`tools/`) and tasks (`tasks/`) in the code repository. Neither the original research checkout nor private dataset-processing code belongs in either release. The two label recipes, `replies/repro_decisions.py` and `replies/repro_responses.py`, are Kaggle dataset assets, not Git-tracked source. In a suitable published version they ship next to the replies table; use `--with-recipes` to download them explicitly. The downloader never executes them.

Get a token's or wallet's trading history **strictly before** a timestamp or block. Both readers return PyArrow tables without loading all trades into memory.

**Citation and redistribution:** See [how to cite MEMEBench and the public-release checklist](docs/data-release.md). The current private Kaggle export is not cleared for public redistribution.

## Quickstart: download and run

From the code checkout:

```sh
python3 -m pip install 'kaggle>=2.2.5' pyarrow
python3 download_datasets.py --dry-run
python3 download_datasets.py
```

The script downloads the canonical files from [`takiwang/meme-bench`](https://www.kaggle.com/datasets/takiwang/meme-bench) into this checkout's `datasets/`. If Kaggle asks for authentication, [configure the Kaggle CLI](https://github.com/Kaggle/kaggle-cli#authentication) first. Specify `--version N` to pin a release for a reproducible run, or `--dest /path/to/data` to keep data elsewhere. The dry run checks the version's file list without transferring the dataset. Older Kaggle versions do not contain the canonical tables and are rejected before the large download. Existing local data is not overwritten. Allow the disk space reported by the dry run.

Use `Evaluation.from_dataset(Path("."))` with the default destination, or pass the custom directory when using `--dest`. Use the local `tools/` and `tasks/` code; no Python module is loaded from the downloaded dataset. For an already mounted compatible Kaggle dataset, pass its mount path directly and skip the download.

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
| `tools/` | One Python file per public query and metric. |
| `datasets/tasks/copy_trading/copy_trading.parquet` | One task table ordered globally by first-buy time and sample ID; includes the paper-cohort flag and evaluator-only outcome columns. |
| `tasks/copy_trading/` | [Modern task](tasks/copy_trading/README.md): three roles with bounded MEMEBench query tools. |
| `tasks/copy_trading_original/` | [Original-paper task](tasks/copy_trading_original/README.md): the paper's three roles, paper-format input fields, and a separate bound tool. |

Trading keeps 13 projected source fields, including the USD value of each swap leg. The two original verification flags are not included in the projected trades; they remain in Kaggle version 1. Wallet and token trade history return `dex` as an observed venue signal. The duplicate `onchain_uri` was removed from token metadata; `uri` is retained. The private curated reply table retains usernames but omits profile images. Launch cohort tags are retained; the launch-level Boolean is derived from the tags. Retained launch, reply and transfer fields keep their original values. For a direct local scan read only `datasets/trading/trading.parquet`. Do not combine it with any historical copies. On unchanged Kaggle V6 use its original trading shards and `datasets/trading_by_wallet/` instead; the reader also recognizes the former split `by_coin/` + `by_wallet/` layout when no canonical artifacts are present. Incomplete canonical data or mismatched indexes raise an error rather than silently falling back.

## Run the task

Choose the [modern task](tasks/copy_trading/README.md) to give the agent sample-bound query tools, or the [original-paper task](tasks/copy_trading_original/README.md) to give it the paper's pre-shaped inputs via one role-specific tool. Both use the same canonical dataset, with task-local trusted evaluators. Register only the chosen task's tools, and keep labels and unrestricted history out of the model session.

### Derived fields

Comment Bot is the only model-generated semantic label in the current dataset layout. The older MiniMax annotation files are earlier variants of the same label. Other derived fields are separate: the approximate paper mint-cohort flag on the decision table does not establish original-paper row membership, and evaluator-only `profitable`, `outcome`, and `net_swap_cashflow_usd` in `tasks/copy_trading/copy_trading.parquet` come from trading outcomes. Token metadata quality flags come from collection; they are not model labels. Graduation uses observed event time, and bundle/sniper/bump tools calculate signals from the visible prefix rather than reading additional pre-labeled columns.

### Comment Bot label provenance

The paper-reproduction labels are model predictions based on the [CopyTrading paper's published prompt and its examples](https://github.com/lyc0603/meme/blob/56788d3c871eedd156a0a3983254717cbee90222/environ/prompt.py#L8-L121). They reproduce a feature of the paper; they are not verified accounts or an endorsement of the detection method. A cache-compatible rendition may restate the same instructions while retaining all original examples. Such a rendition is reported as an expanded prompt, not a verbatim one; the serving model and exact prompt version should accompany the labels. This is separate from MEMEBench's query rule, which flags a coin when at least three such comments are visible strictly before the cutoff.

**Taki's alternative hypothesis (not used for the paper-reproduction labels):** consider what the poster is trying to gain. On pump.fun, Taki would not normally treat a negative comment as Bot evidence. A competing coin with the same name trying to divert attention is one plausible exception, and requires evidence of that rivalry and redirection. This is a proposed motive-based approach, not an implementation or a validation claim.

## Read history

Pin the data version and check out the corresponding code. Set `root` to a local project root or to the Kaggle mount containing `trading/` and `tasks/` directly. Install PyArrow and run from the code checkout so `tools` is importable.

```python
from pathlib import Path

root = Path("/path/to/data-mount")
from tools import HistoryReader, token_replies, token_transfers, token_launches

history = HistoryReader.from_root(root)
cutoff = "2025-07-15T12:00:00Z"
token_rows = history.read_trading_history("<token-address>", cutoff)
wallet_rows = history.get_history_of_trader("<wallet-address>", cutoff)
reply_rows = token_replies(root, "<token-address>", cutoff)
transfer_rows = token_transfers(root, "<token-address>", cutoff)
launch_rows = token_launches(root, "<token-address>", cutoff)

# For replay that should exclude the entire target block:
target_block = 351_000_000
token_before = history.read_trading_history_before_block("<token-address>", target_block)
wallet_before = history.get_history_of_trader_before_block("<wallet-address>", target_block)
```

## Public tool files

| Tool file | Data returned |
| --- | --- |
| `tools/token_history.py` | Swaps where the token is either leg. |
| `tools/wallet_history.py` | Swaps executed by the wallet. |
| `tools/token_replies.py` | Reply timestamps, authors and text; no current likes or profile fields. |
| `tools/token_comment_bot.py` | Counts Bot-labeled replies strictly before the cutoff; reports whether the count exceeds two, with unknown for unresolved decisions. |
| `tools/token_transfers.py` | Recorded transfers of the token, with a timestamp and optional block cutoff. |
| `tools/token_launches.py` | Launch time, block, transaction, creator, and a derived `graduated` flag as of the cutoff. No raw graduation time, block, outcome, or retrospective cohort is exposed. |
| `tools/wallet_rolling_returns.py` | Closed-round USD return statistics, realized profit in SOL and USD, and open positions valued in both currencies. |
| `tools/token_early_buy_signals.py` | Paper-defined early noncreator buy signals, with unknown for insufficient observation. |
| `tools/token_ohlcv.py` | Time-bucketed, observed open/high/low/close and volume, with explicit quote units. |
| `tools/token_gradual_bundle_evidence.py` | Observed target-token transfers and buy patterns for gradual-bundle investigation, without inferring shared ownership or a binary label. |
| `tools/token_bump_evidence.py` | Repeated equal-quantity flips across transfer-linked wallets, scored with the upstream code’s strict >50 threshold. |
| `tools/timing_amount_quantity.py` | Selected first-buy USD amount and token quantity check against frozen TRAIN quartiles. |

The public tool functions are available from `tools`. Underscore-prefixed modules implement the shared readers and storage formats. The four existing history functions are also available from `tools`. On an unmodified Kaggle V6 mount, add `root / "tools"` to the Python search path and import from `memebench.tools` instead. They find the dataset beside the tools by default; set `MEMEBENCH_ROOT` explicitly to use a different root. An existing v2 project that passes the old canonical trading and history-index paths to `HistoryReader` can still use those paths.

Addresses match exactly and are case-sensitive. The token reader matches either swap leg and returns a swap once even if both legs match. The wallet reader returns that trader's swaps across tokens. Timestamp queries require a timezone-aware cutoff (e.g., UTC with `Z`), use `block_timestamp < cutoff`, and sort by `(block_timestamp, ez_swaps_id)`. Block queries use `block_id < target_block` and sort by `(block_id, ez_swaps_id)`. The matching cutoff field must be present on a row. Neither result ordering determines execution order within a block. For backtesting, choose the cutoff using only information available at the decision point.
