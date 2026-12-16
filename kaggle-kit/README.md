# Kaggle Kit · Copy trading

[Download the current release notebook](https://raw.githubusercontent.com/realTaki/memebench/main/kaggle-kit/MemeBench.ipynb)
and import it into a fresh **private** Kaggle notebook. Use a CPU session
with Internet enabled for Git, dependency installation and the provider.
The answering agent receives only its assigned observations and MCP tools.
Only the settings cell needs editing. Set `COMMIT` to the agreed V10-compatible
checkout and attach [dataset version 10](https://www.kaggle.com/datasets/takiwang/meme-bench?datasetVersionNumber=10).
If your evaluation issue specifies a different commit, download the notebook
from that same commit instead. Do not mix a notebook from `main` with a
pinned runner from another revision.

| Mode | Settings | Outcome |
| --- | --- | --- |
| `smoke` (default) | Leave the defaults, then Run All. | One invented case through the scripted reference agent. No dataset, key, model request or score. |
| `preview` | Pin the source and the numbered input below. Choose the arm and agreed count. | Validate the dataset and print a queue fingerprint, with no inference. |
| `live` | Keep preview settings; enable a Secret and set `ALLOW_LIVE = True`. | Use your own API budget; export one scored `results.json`. |

The current protocol uses a 300-second case deadline and no specialist turn or tool-call quotas. Do not submit earlier count-limited runs as current results.

## Mount and preview

1. Copy the **full 40-character commit SHA** agreed in the evaluation issue
   into `COMMIT`. Use a revision containing the Kit. Only the synthetic smoke
   can resolve the current `main` automatically. The checkout and Python
   environment live under a private temporary directory.
2. Use **Add Input** to select version **10** of [takiwang/meme-bench](https://www.kaggle.com/datasets/takiwang/meme-bench).
   If that exact release is unavailable, stay in smoke mode. Earlier versions remain
   pinned to their historical checkouts and results. Set `DATASET` to
   the actual read-only mount and keep the saved execution accessible to reviewers.
3. Set `MODE = "preview"` and run the notebook. Compare the printed commit,
   settings and queue SHA-256 with the agreed run. The Kit calls the selected
   [benchmark launcher](../benchmarks/copy_trading/) with seed 42, paper-only,
   Medium, 300 seconds per case and the analyst protocol of the pinned checkout.
   Keep this release separate from V9 results.
   Use 200 for the main comparison or 500 for a separate extended run.
   The [release check](../tasks/copy_trading/release.py) hashes the token and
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

The trusted [scorer](../tasks/copy_trading/score_run.py) checks the full ordered
ledger, then exports **only** `/kaggle/working/results.json`. Inspect saved
cells and files. Submit the downloaded file unchanged, its SHA-256, the
numbered run link and declared provider in a [result PR](../CONTRIBUTING.md#3-submit-the-aggregate-result).
Maintainers compare bytes with Kaggle and inspect the code, inputs and
execution before accepting. Preserve the official launcher and scoring
logic. Changes to the agent or protocol require a separate comparison.

## Optional local subscription

For Simple Luna, [sign in to Pi using Codex OAuth](../benchmarks/copy_trading/simple-agent+GPT-6-Luna-Medium/agent/README.md)
in a private local environment with the documented Python and Node dependencies.
Use a clean checkout, pass the agreed V10-compatible source SHA, and point
`DATASET` to the V10 dataset root. To reproduce a V9 run, use its original
pinned checkout and a V9 dataset mount instead.

```sh
python kaggle-kit/run.py --mode preview --commit "$COMMIT" \
  --dataset "$DATASET" --dataset-version 10 --count 200 \
  --arm simple-agent+GPT-6-Luna-Medium --auth subscription_oauth
```

After preview, local subscription execution uses `--mode live --allow-live`
with `--output /path/to/private/results.json` in an existing private directory.
Keep that result separate from API runs. Kaggle sessions use Secrets; a local
OAuth run does not carry numbered Kaggle execution evidence. Keep OAuth
files on the machine that owns the login.

## Community Benchmark · V10 paper cohort

This [Kaggle task](benchmark.py) uses the attached V10 release directly.
It draws the 200 paper cases with seed 42, checks the ordered IDs and
point-in-time metadata, then makes one independent decision per case with
Kaggle's selected Model Proxy model. It returns cumulative realized replay
P&L in USD (higher is better), not classification accuracy. Only an explicit
Boolean false skips a case. A tool failure, invalid answer, or missing case
stops the run without scoring a subset. There are no automatic model retries.

From a pinned checkout, export the verification notebook and task:

```sh
python kaggle-kit/build_task.py --preflight check.ipynb
python kaggle-kit/build_task.py task.py
# Alternatively, export task.ipynb for the web editor.
```

Attach [takiwang/meme-bench V10](https://www.kaggle.com/datasets/takiwang/meme-bench?datasetVersionNumber=10)
in a fresh Kaggle session. Run the check notebook first: `V10_COHORT_OK`
confirms the queue without calling a model or generating a score.
The builder embeds tracked source, not data. Missing PyArrow or MCP
dependencies are installed from PyPI. The task uses Kaggle's installed
`kaggle_benchmarks` SDK (tested against 0.6.3).

The final task cell calls `.run(kbench.llm)` and consumes model quota.
For CLI upload use `kaggle b t push memebench-copy-trading-v10 -f task.py -d takiwang/meme-bench`;
repeat the dataset flag on **every** push. The task checks the release at runtime.
Keep the backing notebook private if publishing scores only. Review visibility of
model conversations separately: the task sends numeric and Boolean MCP features,
never the replay labels, raw identities, comments, or sample IDs.

This fixed-evidence model comparison is separate from the autonomous-agent
leaderboard; it does not create a MEMEBench contribution receipt.
