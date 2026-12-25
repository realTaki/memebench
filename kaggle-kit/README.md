# Kaggle admission
For new native runs, use the [same local Harbor entry](../benchmarks/copy_trading_zeroshot/kaggle/README.md) with the two mounted releases. Hosted native Harbor admission remains separate and not yet verified on Kaggle. Existing fixed-feature hosted Community Benchmark source below remains a distinct protocol. The old non-Harbor notebook and launch code are archived at [Git c7d3fc8](https://github.com/realTaki/memebench/tree/c7d3fc899e70eadd0dfff3911b4e5439c02be3d9/kaggle-kit), not current run instructions; existing results retain their exact execution pins.

## Check local readiness without a model

On a compatible local Python environment with `pyarrow==26.0.1`,
`mcp==1.30.0` and `jsonschema`, use a clean checkout and your local copies
of the two pinned V1 inputs. For the default local layout created by
[`datasets/download_datasets.py`](../datasets/download_datasets.py) and [`tasks/download_tasks.py`](../tasks/download_tasks.py):

```sh
python kaggle-kit/run.py --mode local-readiness --commit "$(git rev-parse HEAD)" \
  --dataset ./datasets --dataset-version 1 --task-dataset-version 1
```

For split local inputs, give the shared root to `--dataset` and the directory
containing `examples.parquet` to `--task-dataset`. This mode verifies the same
ordered paper-200 cohort (seed 42), calls the native timing MCP tools
`token_metadata` and `timing_entry_context` for its first case, then submits
one fixed **Follow** decision to the official replay scorer. It reports tool
and scoring times and a single simulated P&L, with a 300-second deadline for
the entire check. It uses no model, credentials or network and does not write
a contribution `results.json`.

The native reader can use its validated local trader-history sidecar when
present. The original hosted Kaggle inputs still reject local overrides. A
local readiness result is neither a hosted check nor a full-roster result.

## Kaggle Community Benchmark

The [Copy Trading ZeroShot source](benchmark.py) sets a five-minute model-request timeout for each question. Its historical SDK registration name is `MEMEBench Copy Trading`. For the separate 30-minute fit and shared 30 × N-second live window (100 minutes for 200 signals), see [Copy Trading Modeling](../tasks/copy_trading_modeling/README.md).

The ZeroShot task draws the 200 paper cases with seed 42
from the same split V1 inputs as the Kit. It checks ordered sample IDs and
point-in-time metadata, then makes one independent decision per case with
Kaggle's selected Model Proxy model. It returns cumulative realized replay
P&L in USD, not classification accuracy. A tool failure, invalid answer or
missing case stops the run without a score. There are no automatic model retries.

Export both files from the agreed commit:

```sh
python kaggle-kit/build_task.py --preflight check.ipynb
python kaggle-kit/build_task.py task.py
# Alternatively, export task.ipynb for the web editor.
```

Attach [shared MEMEBench data V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1)
and [private CopyTrading examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1)
as separate read-only Kaggle inputs. Run the check notebook first:
`COHORT_OK` reports the ordered-ID and metadata fingerprints without calling
a model or producing a score. The export includes only tracked source, not
data. The benchmark runtime must provide the Kaggle Benchmark SDK, and the
export installs Python dependencies from PyPI if missing.

The final task cell calls `.run(kbench.llm)` and consumes model quota. Keep
the backing task and scoring input private; the model receives only numeric
and Boolean pre-trade MCP features, never raw addresses, comments, sample
IDs or scoring labels. This track compares models on fixed evidence,
separately from the autonomous-agent leaderboard; it does not produce
a MEMEBench contribution receipt.
