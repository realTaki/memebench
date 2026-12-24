# Kaggle Kit · Copy trading

[Download the current release notebook](https://raw.githubusercontent.com/realTaki/memebench/main/kaggle-kit/MemeBench.ipynb)
and import it into a fresh **private** Kaggle notebook. Use a CPU session
with Internet enabled for Git, dependency installation and the provider.
The answering agent receives only its assigned observations and MCP tools.
Only the settings cell needs editing. Set `COMMIT` to the agreed checkout and attach [shared MEMEBench data V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1) and [CopyTrading examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1).
If your evaluation issue specifies a different commit, download the notebook
from that same commit instead. Do not mix a notebook from `main` with a
pinned runner from another revision.

| Mode | Settings | Outcome |
| --- | --- | --- |
| `smoke` (default) | Leave the defaults, then Run All. | One invented case through the scripted reference agent. No dataset, key, model request or score. |
| `preview` | Pin the source and the two numbered inputs below. Choose the arm and agreed count. | Validate the dataset and print a queue fingerprint, with no inference. |
| `live` | Keep preview settings; enable a Secret and set `ALLOW_LIVE = True`. | Use your own API budget; export one scored `results.json`. |

The current protocol uses a 300-second case deadline and no specialist turn or tool-call quotas. Do not submit earlier count-limited runs as current results.

## Mount and preview

1. Copy the **full 40-character commit SHA** agreed in the evaluation issue
   into `COMMIT`. Use a revision containing the Kit. Only the synthetic smoke
   can resolve the current `main` automatically. The checkout and Python
   environment live under a private temporary directory.
2. Use **Add Input** to select [shared MEMEBench data V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1) and [CopyTrading examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1).
   Set `DATASET` and `TASK_DATASET` to their actual read-only mount paths.
   Use smoke mode if either release is unavailable. Keep the saved execution accessible to reviewers.
3. Set `MODE = "preview"` and run the notebook. Compare the printed commit,
   settings and queue SHA-256 with the agreed run. The Kit calls the selected
   [benchmark launcher](../benchmarks/copy_trading_zeroshot/) with seed 42, paper-only,
   Medium, 300 seconds per case and the analyst protocol of the pinned checkout.
   Keep this release separate from V9 results.
   Use 200 for the main comparison or 500 for a separate extended run.
   The [release check](../tasks/copy_trading_zeroshot/release.py) hashes the token and
   launch files, checks remaining data headers or footers, and verifies the
   order and point-in-time metadata returned for every case. Expect 200/200
   or 499/500 available name/symbol pairs, including the escaped pair. All cases remain in the queue.
   Live runs repeat the check before retrieving the API key.

## Execute and submit

In **Add-ons → Secrets**, grant this notebook the matching Secret. Enter
the key in Kaggle's secret manager only.

| `ARM` | Secret | Provider route |
| --- | --- | --- |
| `simple-agent+GPT-6-Luna-Medium` | `OPENAI_API_KEY` | Official OpenAI Responses endpoint. Confirm access to the exact model. |
| `simple-agent+Step-5-Medium` | `STEP5_API_KEY` | Set `STEP5_BASE_URL` to the trusted issuer's HTTPS base, omitting the final `/responses`. Agree on the endpoint with reviewers first. |
| `pi-agent-session+Step-5-Medium` | `STEP5_API_KEY` | Same trusted Step-5 base. Pi scratch files are in memory. |
| `codex-sdk+Step-5-Medium` | `STEP5_API_KEY` | Same trusted Step-5 base. Requires native Linux sandbox support. |

Use one private CPU notebook per arm. Pi and Codex preview also check the
installed runtime without opening Secrets. Codex must be able to create a
separate network namespace and hide the dataset, private files and other
process environments from its agent. A failed sandbox check blocks that arm;
use a compatible Linux host and keep the other notebooks independent.
The private Kaggle CPU smoke passed dataset/queue validation, the 200-case
mock run and a transport fixture for Simple and Pi. On the tested Kaggle CPU
runtime, Codex passed the mock run but its native bubblewrap namespace
preflight failed. Do not grant a Secret or start Codex on a host that fails
this check. On a compatible Linux host, rerun `--mode preview --check-runtime`
before using any key. These checks did not call Step-5 or produce benchmark
scores.

The trusted runner needs outbound access to the provider. The agent gets
no web search, personal plugins or direct access to the dataset.
Simple Step-5 uses Python alone. Where needed, setup verifies the [Node.js 22.22.1 archive](https://nodejs.org/en/blog/release/v22.22.1)
and runs `npm ci` from the repository lockfile. Select `live` and opt in only
after checking your provider budget. Each new execution can incur charges.
Use **Save & Run All** and wait for the numbered version to finish. A timeout
counts as a skip. An unresolved execution error blocks scoring. Check the
failed stage's log under the session's `private` directory before retrying;
raw logs are temporary and must stay out of saved output. For a private Codex run, set
`PRIVATE_TRACE = True` to retain local command audit indicators and exit
status. These are review signals, not proof of access. Command text and
output are not included in the command audit.

The trusted [scorer](../tasks/copy_trading_zeroshot/score_run.py) checks the full ordered
ledger, then exports **only** `/kaggle/working/results.json`. Inspect saved
cells and files. Submit the downloaded file unchanged, its SHA-256, the
numbered run link and declared provider in a [result PR](../CONTRIBUTING.md#3-submit-the-aggregate-result).
Maintainers compare bytes with Kaggle and inspect the code, inputs and
execution before accepting. Preserve the official launcher and scoring
logic. Changes to the agent or protocol require a separate comparison.

## Optional local subscription

For Simple Luna, [sign in to Pi using Codex OAuth](../benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/README.md)
in a private local environment with the documented Python and Node dependencies.
Use a clean checkout, pass the agreed source SHA, and point `DATASET` to the unified local root
installed by [the two separate downloaders](../README.md#run-with-authorized-benchmark-data). To reproduce V8–V10 runs, use their
original pinned checkout and matching archived dataset.

```sh
python kaggle-kit/run.py --mode preview --commit "$COMMIT" \
  --dataset "$DATASET" --dataset-version 1 --task-dataset-version 1 --count 200 \
  --arm simple-agent+GPT-6-Luna-Medium --auth subscription_oauth
```

After preview, local subscription execution uses `--mode live --allow-live`
with `--output /path/to/private/results.json` in an existing private directory.
Keep that result separate from API runs. Kaggle sessions use Secrets; a local
OAuth run does not carry numbered Kaggle execution evidence. Keep OAuth
files on the machine that owns the login.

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

The [Copy Trading ZeroShot source](benchmark.py) sets a five-minute model-request timeout for each question. Its historical SDK registration name is `MEMEBench Copy Trading`. For the separate 30-minute fit and five-minute batch task, see [Copy Trading Modeling](../tasks/copy_trading_modeling/README.md).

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
