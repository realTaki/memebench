# Kaggle admission — Copy Trading ZeroShot

Existing private [MEMEBench benchmark](https://www.kaggle.com/benchmarks/takiwang/memebench).
The existing [Copy Trading task v1](https://www.kaggle.com/benchmarks/tasks/takiwang/memebench-copy-trading/1) is the earlier Python/notebook fixed-feature evaluation, not the native Harbor task.

## Native job entry

Use the same existing Harbor 0.15.0 runner and task implementation, with the two pinned private data releases mounted on the **trusted Docker host**:

- `takiwang/memebench/versions/1` → shared dataset root (trading, transfers, launches, replies, tokens).
- `takiwang/memebench-copytrading-task/versions/1` → directory containing `examples.parquet`.

For example, on a host where these mounts and the canonical checkout are available:

```sh
export MEME_SHARED=/kaggle/input/memebench
export MEME_EXAMPLES=/kaggle/input/memebench-copytrading-task
benchmarks/copy_trading_zeroshot/kaggle/run.sh \
  benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/config.json \
  42 200 --dry-run
```

Use actual mounted paths; these names are illustrative. The existing runner derives the seeded roster, records its hash, expands N independent Harbor task descriptors, and validates the native JobConfig. The real local run uses a single shared MCP container (2 CPUs, 8 GiB) and N fresh Agent containers (1 CPU, 6 GiB), one active trial at a time, 300 seconds per question. The raw dataset and answer labels are mounted only on the evaluator side. Dry-run launches no model or Agent. An actual run additionally needs the selected supported provider/harness authorization; the local subscription route is not itself a Kaggle-hosted model adapter.

## Hosted admission status (2026-12-24)

The published Kaggle [Harbor starter](https://github.com/Kaggle/kaggle-benchmark-harbor-starter-template) starts Docker-in-Docker and runs `harbor run -p "$KAGGLE_TASK_PATH"`. The current official installed Kaggle SDK exposes:

- `ApiCreateBenchmarkTaskRequest.definition.harbor_kaggle_datasets` with a versioned `definition_source.dataset_version_slug`, its `sub_path` directory containing one `task.toml`, and pinned `dataset_mounts`.
- `ApiAddTasksToBenchmarkRequest` to attach a task to an existing benchmark/version.
- `n_attempts`, which repeats the same task, and `session_concurrency`; neither generates N distinct seeded tasks.
- `ApiBatchScheduleBenchmarkTaskRunsRequest`, which selects existing task/model/agent slugs but exposes no arbitrary seed, N, job manifest or pre-run host command.

The native local job needs host-side roster expansion and the custom persistent-MCP environment in its JobConfig. The hosted single-task interface does not expose that job-level lifecycle or runtime parameterization. The official runner image alone does not establish that the hosted service permits overriding its entry point or pinning these two private host mounts. The separate Docker-image definition also does not expose the Harbor pinned dataset-mount field.

**Do not submit the old fixed-feature task or a repeated single Harbor case as the ZeroShot protocol.** That would change the evaluation. Hosted admission of one dynamic ZeroShot task therefore needs Kaggle support for a dataset-level Harbor JobConfig (or a custom host entry point with pinned data mounts and model/harness routing) and runtime seed/N inputs. With that capability, the entry above and unchanged canonical native taskset are the integration path.

No new benchmark/task, dataset version, public release, or model run is created by this entry. The existing private benchmark stays unchanged until its hosted admission can represent the actual protocol.

## Native chronological multi-step alternative

Harbor 0.15.0 (the version in the Kaggle starter) also supports `[[steps]]`:
[official task configuration](https://github.com/harbor-framework/harbor/blob/main/docs-mintlify/tasks/configuration.mdx).
Its actual installed `MultiStepTrial` runs each step on the same live environment;
the runner creates a new `AgentContext` and invokes the selected agent at each
step, but the underlying agent object, installed harness, and filesystem may
persist. Never describe this as independent-container ZeroShot.

The candidate `chronological.py` materializes one native Harbor task containing
N ordered steps, each with a 300-second Agent budget and trusted sidecar collection.
For fixed seed 42 / N=200, the actual original sampled cohort contains 200
distinct timestamps and blocks. Sorting the original sampled membership strictly
chronologically therefore requires no replacement or omission.

```sh
# Use the existing Harbor Python interpreter (the one installed with Harbor).
python benchmarks/copy_trading_zeroshot/kaggle/chronological.py \
  materialize /path/to/private-task-source --seed 42 --size 200
```

The candidate builds the evaluator from repository source, with no uploaded or
baked credentials. It expects the Kaggle-provided model/harness to run natively
inside the Agent container; there is no custom provider route. For admission,
mount the pinned releases at `/kaggle-assets/memebench` and
`/kaggle-assets/memebench-task` on the trusted Harbor executor. Compose maps
these read-only to the MCP sidecar only. Role MCP endpoints are bound to the
current case. The trusted collect hook grades the sealed submission privately,
clears old query artifacts, and advances to the next chronological case.
Unanswered steps do not activate another case. Final rewards retain cumulative
USD P&L, scored-case count and explicit cohort completion.

Scope: **chronological shared environment; no fit phase**. Previous observations
can remain in the participant's memory, hence this is not the same protocol as
fresh-container ZeroShot. For a cohort with simultaneous or nonmonotonic blocks,
strict chronology cannot certify no lookahead; use independent trials rather than
silently deleting or replacing samples. The current seed42/N200 has no such ties.
The fixed seed and N are task materialization parameters, not Kaggle runtime
request parameters.

Locally verified: official Harbor parser accepted all 200 step descriptors;
Docker Compose configuration rendered successfully; chronological real cohort
membership, synthetic submission gate and private cumulative scoring were tested.
No model request was made. A real local Harbor runtime test subsequently passed (see below). **Not yet hosted:**
Kaggle must allow the multi-step definition, Docker-in-Docker mounts on the
trusted executor without exposing raw files to the participant, collect hooks,
and the full N×300-second budget. A trusted step-end hook activates the next
case only after submission; in a reused environment a deliberately lingering
participant background process could access it before the next agent phase.
Exact equivalence of per-case context/clock isolation would require a trusted
step-start reset hook; do not claim it merely from a fresh `AgentContext`.

### Local runtime / hosted admission receipt (2026-12-24)

- Local Harbor 0.15.0, actual release data, seed42 / N3, scripted oracle
  (no model), one native multi-step trial: 3/3 submitted, 0 exceptions,
  cohort_complete=1, cumulative realized P&L = $0.47836821156154985 (77 seconds
  full job). Original ordinals 2→1→3 strictly chronological. Every step used
  the same Agent hostname; the persistent sidecar advanced only after a sealed
  submission, and its private cumulative ledger survived all steps. Previous
  query artifact cleared, current query artifact materialized, arbitrary case
  selection and duplicate submission rejected. The independent native
  verifier passed each step. This used existing local base images and a
  code-only thin evaluator layer, not a formal model benchmark result.
- The native separate-verifier requires a Dockerfile that copies the common
  test script to `/tests/test.sh`; setting a prebuilt verifier docker_image
  bypassed that build. The repaired generator uses one identical verifier
  script/image and its native step environment variable.
- Code-only source [private V1](https://www.kaggle.com/datasets/takiwang/memebench-chronological-task-source)
  uploaded and READY; 675/675 files and byte lengths matched generated source,
  including root `task.toml` (68,135 bytes). Both existing data releases remain
  READY V1. No data rows, user credentials, real model output, or private trial
  receipts were uploaded as source.
- Official SDK `CreateBenchmarkTask` requested
  `memebench-copytrading-chronological` with the native Harbor definition,
  source V1, both pinned data V1 mounts, one attempt, and **only** NOP validation
  (no model candidate). Actual response: `{"error":"Not found"}`.
  Reading the proposed task V1 returned HTTP 403; the authenticated task list
  still contains only the original notebook task. The source and task definition
  paths have been verified; the failed API response does not identify which
  backend admission prerequisite is missing. It is not evidence of a specific
  account feature flag. No leaderboard task was appended.

**Next action:** Kaggle needs to enable or clarify private native Harbor task
creation for this account/source, including the actual Docker asset mounts,
multi-step session support and full-runtime limit. Use the existing source V1
and explicit NOP-only validation, not a new source upload or a duplicate
benchmark. Pinning a speculative default candidate is not documented as
required and would not be a justified workaround.
