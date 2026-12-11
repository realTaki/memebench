# MEMEBench project conventions

## Layout and release boundaries

- `benchmarks/` is the official release surface: final comparable results and ranking, with runnable code/configuration for every entry. Keep pilot results labelled separately; do not populate the ranking with partial or question-specific runs.
- `experiments/` is for the benchmark paper. Use one directory per research question (Q1, Q2, etc.) containing its design, runnable experiment entry and reviewed aggregate results. Reuse official harness/task code instead of copying it. Keep private per-case traces, usage and temporary work in ignored local storage.

- Put real benchmark code and participant instructions in GitHub. Keep data preparation, maintenance, unit and integration tests, smoke scripts, and historical-only artifacts in the ignored local `processing/` directory, not next to production task files. A local Git exclude is not an acceptable substitute for moving a file.
- `tasks/` contains one directory per actual task. Keep each task's sampling, cutoff, scoring, prompts, Agent and MCP service local to that task. Do not add a task-level shared framework or legacy import aliases to hide a move. Each task has one `agent/` plus `run_coin_agent.py`, `run_wallet_agent.py`, and `run_timing_agent.py` for the individual roles.
- Kaggle data versions contain only their documented dataset artifacts. The two label recipes, `replies/repro_decisions.py` and `replies/repro_responses.py`, travel with the dataset, not via GitHub. Keep previous versions and current visibility unless the owner directs otherwise.
- Precompute approved row membership and splits, labels, and deterministic sort order in data preparation when possible. Do not infer original-paper rows from token membership alone, encode unknown as a verified negative, or expose evaluator fields to the agent.

## Participant interface and fidelity

- Both the built-in and external agents use the task-local MCP interface. Launch MCP under an evaluator-controlled identity with read-only code and dataset mounts. Keep raw data, labels, scoring and private case binding out of the answering agent's filesystem. Each MCP session is bound to one issued sample and role; never accept caller-supplied identity or a later cutoff, and never offer direct Python or database fallback.
- Reproduce the original CopyTrading paper against pinned authors' code or primary documentation. Use the authors' few-shot variant for Original, not zero-shot; keep modern prompts/tools independent. Do not claim historical scores, original splits or exact feature parity without verifying each. Preserve source/licensing for required demonstrations.
- Explain user-visible evaluation differences in the existing task README. Put implementation details where calculated; avoid duplicate tables or loose one-off notes and scripts in the task tree.

## Before reporting done

- Inspect the **actual checkout** for leftovers, including ignored and untracked paths: use `find tasks` plus `git ls-files`, and inspect the target commit tree. No internal test, smoke script, stale namespace or dangling import/link in participant task directories.
- Re-run the real entry points, test each task without the other, and use the local `processing/` tests to verify method parity and safety boundaries. Check both allowed tool calls and denial of label, file, alternate role and cutoff access. Do not call paid inference just to smoke-test packaging.
- For long-running jobs, report when execution actually starts with measured ETA or the next check, then report material changes and verified availability proactively. Distinguish local, staged, remotely uploaded, and remote-ready results.
