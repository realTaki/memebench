# Shared Harbor infrastructure

This directory is infrastructure, not a third task. Each task owns its Harbor manifest, MCP adapter and verifier; benchmarks keep only named model/harness entry points and results.

Two containers run while a participant is active: Harbor’s `main` agent and an evaluator-owned `mcp-server` on a private Compose network. Only the latter receives read-only mounts of the shared data and examples (and V2’s private roster). Scoring runs in that sidecar **after** Harbor stops the participant. A fresh verifier container then receives only the aggregate result from the sidecar; it never mounts the dataset. Do not expose the sidecar’s port on the host.

### Fixed local execution resources

Both tasks use the same resource ceilings, regardless of the host capacity:

| Container | Stable local image | vCPU ceiling | RAM ceiling |
| --- | --- | ---: | ---: |
| MCP and evaluator (read-only datasets) | `memebench-mcp:local` | 2 | 8 GiB (8192 MiB) |
| Agent | `memebench-agent:local` | 1 | 6 GiB (6144 MiB) |
| Separate post-run verifier | Ephemeral | 1 | 1 GiB (1024 MiB) |

Participant and MCP swap ceilings equal their RAM limits (no additional swap).
Harbor's native agent parameters and the Compose container limits agree.
The launcher reuses the two stable images when their source fingerprints
match; it rebuilds a tag only after its own source changes. The separate
verifier starts after the participant stops and does not share its budget.

Run one trial at a time on a specified host. The launcher stores
`resources.json` with architecture, CPU model, available logical cores,
trial concurrency, exact image IDs, Docker-observed limits, and kernel cgroup limits when
available. A matching resource ceiling does not make different processors
or host workloads equally fast. For comparable timed runs, use the same
host or a qualified comparable environment; control parallelism and report
the harness/model separately. The 300-second ZeroShot and 1800/300-second
Modeling budgets are wall-clock limits, including provider and tool latency,
not a measure of hardware compute throughput.


Use Docker with Compose and the [Kaggle starter](https://github.com/Kaggle/kaggle-benchmark-harbor-starter-template)'s Harbor version: `uv tool install 'harbor==0.15.0'`. Run from the checkout with existing Docker access:

```sh
benchmarks/copy_trading_zeroshot/oracle+scripted/run.sh --seed 73 --size 3
benchmarks/copy_trading_modeling/oracle+scripted/run.sh
```

These use invented read-only fixtures, no credentials, model calls or real trades. Checked aggregate receipts: [ZeroShot](../../benchmarks/copy_trading_zeroshot/oracle+scripted/qualification.json) and [Modeling](../../benchmarks/copy_trading_modeling/oracle+scripted/qualification.json). ZeroShot runs a native Harbor dataset job with three distinct synthetic trials by default (true, false and a test-only eight-second timeout). Its normal case manifest retains 300 seconds; the oracle never invokes a model. V2 exercises one fit and 200 sequential live decisions (1,800 seconds + 300 seconds total for live). A new MCP client connection per stage/ordinal cannot use its previous scope; the V2 answering process is still one Harbor agent, not 201 isolated model contexts.

### ZeroShot native batch

The normal cohort uses `--seed 42 --size 200`; pass another integer seed and positive size to select a different deterministic paper-only cohort. Each requested ordinal becomes one native Harbor task generated from the canonical template, and a job dispatches those trials sequentially (`-n 1`, attempts 1, no retries). The released shared data and private roster are mounted read-only only in the MCP sidecar; no dataset is copied for each case. Each Agent receives a fresh context, reads `get_case` and its role-bound MCP observations, and submits one Boolean. The evaluator writes the decision to disk before acknowledging it. Harbor's 300-second Agent phase is the deadline authority; the trusted batch runner uses the phase receipt to classify actual timeouts as skips and rejects unresolved failures. The original `score_run.evaluate` validates a real, complete ledger and sums realized replay P&L, rather than using Harbor's mean reward. Nonstandard seed/size combinations are separate cohorts and must not be pooled into the pinned leaderboard.

Run an actual read-only preflight of the selected release and native taskset without inference:

```sh
benchmarks/copy_trading_zeroshot/codex+GPT-6.3-Astra-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200 --dry-run
```

The dry run verifies the release, produces a private ordered roster and a hashed taskset plan, and validates every generated native task. Temporary descriptors are removed; no extra repository, data copy or model request is made. `--case N` is reserved for an explicit single synthetic diagnostic.

The ZeroShot local trial network is internal (main can reach only the MCP sidecar). Harbor 0.15 Docker cannot enforce a provider-domain allowlist, and `network_mode=none` would also break MCP. Real model runs are therefore gated until an approved provider-only route is validated with the same taskset, resources and mounted data. Do not grant unrestricted Internet for a point-in-time result. The existing Kaggle Community SDK task is a separate fixed-feature benchmark, not this Harbor job.

### Modeling

For a **separately authorized Modeling run**, supply original release mounts and run the corresponding model/harness directory's `run.sh`. The adjacent `config.json` specifies model, harness and effort. Configure the underlying harness per the [Harbor documentation](https://docs.harborframework.com/agents). Modeling requires a directory containing only the private, owner-readable `roster.json` and its separately pinned SHA-256:

```sh
benchmarks/copy_trading_modeling/codex+GPT-6.3-Astra-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples \
  --roster /private/approved-roster --roster-sha256 "$APPROVED_SHA256"
```

The launcher builds the local evaluator from tracked source, not the entire working directory. Harbor writes private trial output to `processing/harbor-jobs/` unless `--jobs-dir` is supplied. Inspect `<job>/<trial>/result.json` and its matching sidecar evidence. A ZeroShot job also writes `batch-plan.json`, `resources.json`, private roster/decision receipts, and `batch-result.json`. Only a complete, unique ordered ledger is eligible for aggregate replay; explicit Harbor deadline timeouts are skips, while infrastructure or provider failures prevent a formal score. Modeling retains its independent fit/live deadline and incomplete-run rules. Keep provider logs, credentials, private roster and per-case data out of published results.

**Kaggle:** this is a local Docker environment, not a registered or hosted Kaggle benchmark. On a supported hosted runner the original Kaggle Datasets belong only in the evaluator container, and the same resource ceilings must be verified there before reporting comparative scores. Do not use local host bind paths or assume a two-container local pass proves hosted dataset delivery, model cancellation, isolated model memory, private artifact retention, or authorized publication. The [hosted admission checklist](../../kaggle-kit/harbor-private-admission.md) remains separate.
