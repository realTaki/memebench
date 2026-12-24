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
