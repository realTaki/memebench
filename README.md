# MEMEBench: historical trades and wallet activity

MEMEBench evaluates an agent's historical copy-trading decisions: follow or skip a source wallet's first buy, aiming to maximize total simulated realized USD profit across the selected signals, not classification accuracy. Agents receive only evidence available at the decision time through MCP tools, while a separate evaluator holds the outcomes and replays followed positions. The evaluator reports cumulative historical replay investment, profit/loss and ROI; model cost and time are tracked separately. These are research metrics, not live trading results or recommendations.

- [**Copy Trading ZeroShot**](tasks/copy_trading_zeroshot/README.md): each case gets its own five-minute decision budget. There is no separate modeling stage.
- [**Copy Trading Modeling**](tasks/copy_trading_modeling/README.md): fit on seed-split pre-cutoff history for up to 30 minutes, then answer N chronological signals within **one shared 30 × N second window** (250 minutes for the current 500; 100 minutes for historical 200). Report these results separately from ZeroShot.

Directory names describe the two protocols. Published V1 scorecards retain their original `copy_trading` schema ID and the released `tasks/copy_trading/examples.parquet` dataset key. “V2” / `copy-trading-v2` in earlier publications refers to Modeling; historical IDs and recorded scores are unchanged.

- **Contribute a run:** Start with a small common blind subset and a pinned protocol. A full sweep is optional. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [comparison contract](docs/benchmark-comparison.md).

**Data access:** Current mainline runs pin [shared MEMEBench data V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1) with [CopyTrading examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1) for ZeroShot200, or [CopyTrading examples V2](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/2) for Modeling500. Historical Modeling200 results retain their original V1 example pin. The numbered datasets remain private: a GitHub fork grants code access, not dataset access. Obtain authorized access to the exact shared and task-data versions for your run (or use existing verified local copies); if either is unavailable, use the synthetic Harbor qualification below. The separate legacy V8 release is for archival reproductions at the original commit. See [citation guidance and data-release gates](docs/data-release.md).

## Quickstart: no dataset or account

The runnable quickstart needs a Git checkout, including its Git metadata. The
launcher records the exact commit and builds images from the committed source,
rather than an unversioned working copy. A GitHub/DOI ZIP or tar source export
by itself lacks that metadata: it is an archival snapshot, not a standalone
runnable checkout. For a cited release or result, clone the repository and
check out its exact recorded release tag or full commit (replace the placeholder
below). Do not initialize a new Git history in an exported archive.

```sh
git clone https://github.com/realTaki/memebench.git
cd memebench
git checkout --detach RELEASE_TAG_OR_FULL_COMMIT
uv tool install --with 'pyarrow==27.0.0' 'harbor==0.15.0'
tasks/_harbor/tests/copy_trading_zeroshot/run.sh
tasks/_harbor/tests/copy_trading_modeling/run.sh
```

These [synthetic native Harbor qualifications](tasks/_harbor/README.md) exercise the actual task orchestration, MCP and scorer using invented cases and scripted participants. They download no benchmark dataset, make no model requests, and are not benchmark results. Add `--dry-run` to either script to verify its task descriptors and recorded source without starting any containers.

## Run with authorized benchmark data

The current runnable benchmark uses [native Harbor](tasks/_harbor/README.md) from this checkout. The [Kaggle entry](benchmarks/copy_trading_zeroshot/kaggle/README.md) accepts the same two mounted releases; hosted native Harbor registration is not yet verified. The legacy hosted fixed-feature task is documented separately in [Kaggle Kit](kaggle-kit/).

For a local download from the code checkout:

```sh
python3 -m pip install 'kaggle>=2.2.5' pyarrow
# Shared data: default destination datasets/
python3 datasets/download_datasets.py --version 1 --dry-run
python3 datasets/download_datasets.py --version 1

# Task examples V1 (ZeroShot200; historical Modeling200)
python3 tasks/download_tasks.py --version 1 --dry-run
python3 tasks/download_tasks.py --version 1

# Official examples V2 (current Modeling500; keep V1 intact)
python3 tasks/download_tasks.py --version 2 --dest datasets/tasks/copy_trading_v2 --dry-run
python3 tasks/download_tasks.py --version 2 --dest datasets/tasks/copy_trading_v2
```

The two downloaders are independent: [shared data](datasets/download_datasets.py) reads Kaggle `takiwang/memebench/1` (seven canonical files, optionally two labeling recipes); [task examples](tasks/download_tasks.py) reads the explicitly numbered [task examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1) or [task examples V2](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/2). V2 is the verified immutable `examples.parquet` with point-in-time initial metadata embedded in the table; it preserves all V1 row values and identities. No private metadata pack is required for V2. See [the release verification](docs/kaggle-task-metadata-v2/verification.json). Both tasks use the same canonical dataset format. Each logical MCP service receives the task, seed, size and scope at startup and samples its own authoritative roster from the selected read-only release. Task code is in this GitHub checkout.

Each script accepts its own `--version` and `--dest /path/to/mount` (the task destination is the exact directory containing `examples.parquet`). The default task-data path preserves the existing V1 release layout; no duplicate copy is required. [Configure the Kaggle CLI](https://github.com/Kaggle/kaggle-cli#authentication) if needed. Each dry run checks only its own release metadata without downloading files. Existing matching-size files are reused without overwriting them; run the evaluator's release verification before use.

Use the shared and task directories in the chosen task's trusted MCP launcher; when either destination is customized, pass the exact mounts using the launcher's shared-data and task-data options (for native Harbor, `--shared` and `--examples`). Mount data only on the trusted server, not the agent. No Python module is loaded from the downloaded dataset. For an already mounted compatible Kaggle dataset, pass the shared mount as `--dataset` and the task mount as `--task-dataset`; no download is needed.

## Reproduce an official native cohort

Use a clean fork checked out at the result's recorded Git revision, your own authorized access to the exact recorded shared/task dataset versions, and your own subscription login for the named model. Install the host prerequisites in the [Harbor setup](tasks/_harbor/README.md). From the repository root, the existing tracked entries run each of the six Luna Medium benchmark configurations (both tasks, three Harnesses):

```sh
for task in copy_trading_zeroshot copy_trading_modeling; do
  if [ "$task" = copy_trading_modeling ]; then
    examples="$PWD/datasets/tasks/copy_trading_v2"; n=500
  else
    examples="$PWD/datasets/tasks/copy_trading"; n=200
  fi
  for harness in simple-agent pi-agent-session codex-sdk; do
    "benchmarks/$task/$harness+GPT-6-Luna-Medium/run.sh" \
      --shared "$PWD/datasets" --examples "$examples" \
      --seed 42 --size "$n" --paper-sample --dry-run
  done
done
```

This validates the local task descriptors without inference. Add
`--qualify-server-roster` alongside `--dry-run` to also start the real MCP
service against its selected read-only release and verify the server-authored
roster receipt, without starting an Agent. Remove both dry-run flags for an
actual model evaluation. This example runs the six
configurations sequentially, one job at a time; use the documented shared-MCP
launcher for a co-located run with the corresponding recorded topology.
The generated task manifests, roster, scores and private run logs go under
`processing/harbor-jobs/`; no private patch or separate source checkout is
required. A fresh reproduction targets the same *experimental procedure*,
not guaranteed identical answers or provider latency. See the individual
Q1–Q4 entries under [experiments/](experiments/) for controls, results and
repeatability.

## Benchmark results and research experiments

- [`tasks/`](tasks/) owns each task’s rules, MCP service and grading. Both Copy Trading tasks use the [shared Harbor infrastructure](tasks/_harbor/README.md) for local two-container runs.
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
| `datasets/tasks/copy_trading/examples.parquet` | One task table ordered globally by first-buy time and sample ID; includes the paper-cohort flag and evaluator-only outcome columns. |
| `tasks/copy_trading_zeroshot/` | [Modern task](tasks/copy_trading_zeroshot/README.md): three roles with bounded MEMEBench query tools. |

Trading keeps 13 projected source fields, including the USD value of each swap leg. The two original verification flags are not included in the projected trades; they remain in version 1 of the archived `takiwang/meme-bench` dataset. Wallet and token trade history return `dex` as an observed venue signal. The duplicate `onchain_uri` was removed from token metadata; `uri` is retained. The private curated reply table retains usernames but omits profile images. Launch cohort tags are retained; the launch-level Boolean is derived from the tags. Retained launch, reply and transfer fields keep their original values. For a direct local scan read only `datasets/trading/trading.parquet`. Do not combine it with any historical copies. On unchanged Kaggle V6 use its original trading shards and `datasets/trading_by_wallet/` instead; the reader also recognizes the former split `by_coin/` + `by_wallet/` layout when no canonical artifacts are present. Incomplete canonical data or mismatched indexes raise an error rather than silently falling back.

## Run the task

Use the [Copy Trading task](tasks/copy_trading_zeroshot/README.md) with its sample-bound MCP tools and separate trusted evaluator. Keep labels and unrestricted history out of the model session. For the original paper's sample provenance, see the [paper-data notes](docs/author-paper-samples.md).

Code and dataset artifacts are distributed separately. See [licensing and attribution](LICENSING.md). The optional label recipes live only beside the Kaggle replies table; download them with `--with-recipes` if present. The downloader does not execute them. Do not commit private data, scratch processing outputs, credentials or private run artifacts. Reusable benchmark launchers, task code, tests and reviewed documentation belong in the canonical Git tree.

### Derived fields

Comment Bot is the only model-generated semantic label in the current dataset layout. The older MiniMax annotation files are earlier variants of the same label. Other derived fields are separate: the approximate paper mint-cohort flag on the decision table does not establish original-paper row membership, and evaluator-only `profitable`, `outcome`, and `net_swap_cashflow_usd` in `tasks/copy_trading/examples.parquet` come from trading outcomes. Token metadata quality flags come from collection; they are not model labels. Graduation uses observed event time, and bundle/sniper/bump tools calculate signals from the visible prefix rather than reading additional pre-labeled columns.

### Comment Bot label provenance

The paper-reproduction labels are model predictions based on the [CopyTrading paper's published prompt and its examples](https://github.com/lyc0603/meme/blob/56788d3c871eedd156a0a3983254717cbee90222/environ/prompt.py#L8-L121). They reproduce a feature of the paper; they are not verified accounts or an endorsement of the detection method. A cache-compatible rendition may restate the same instructions while retaining all original examples. Such a rendition is reported as an expanded prompt, not a verbatim one; the serving model and exact prompt version should accompany the labels. This is separate from MEMEBench's query rule, which flags a coin when at least three such comments are visible strictly before the cutoff.

**Taki's alternative hypothesis (not used for the paper-reproduction labels):** consider what the poster is trying to gain. On pump.fun, Taki would not normally treat a negative comment as Bot evidence. A competing coin with the same name trying to divert attention is one plausible exception, and requires evidence of that rivalry and redirection. This is a proposed motive-based approach, not an implementation or a validation claim.

## License and citation

Original repository code is licensed under [Apache 2.0](LICENSE). Vendored material retains its own notices and license terms. The private Kaggle releases, [shared data V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1), [task examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1) and [task examples V2](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/2), use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for MEMEBench's original curation, annotations and task/result compilation. Third-party rights remain separate; the license does not change access visibility. See [scope and attribution](LICENSING.md). On 25 December 2026 UTC, the documentation-only [shared data V2](https://www.kaggle.com/datasets/takiwang/memebench/versions/2) corrected the packaged license notice. All nine non-document files were independently SHA-256 verified unchanged; experiments continue to pin V1. See the [verification receipt](docs/kaggle-shared-license-refresh/verification.json).

If you use MEMEBench in a paper or research project, please cite [Taki Wang and the MEMEBench Contributors](CITATION.cff) and the exact repository revision or release. Include exact dataset versions in data-based results. The citation entry will be updated with the verified companion-paper citation after publication.
