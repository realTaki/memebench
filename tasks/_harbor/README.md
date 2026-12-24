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
benchmarks/copy_trading_zeroshot/oracle+scripted/run.sh
benchmarks/copy_trading_modeling/oracle+scripted/run.sh
```

These use invented read-only fixtures, no credentials, model calls or real trades. Checked aggregate receipts: [ZeroShot](../../benchmarks/copy_trading_zeroshot/oracle+scripted/qualification.json) and [Modeling](../../benchmarks/copy_trading_modeling/oracle+scripted/qualification.json). ZeroShot exercises one issued case (three specialist endpoints, one Boolean, 300 seconds per case). V2 exercises one fit and 200 sequential live decisions (1,800 seconds + 300 seconds total for live). A new MCP client connection per stage/ordinal cannot use its previous scope; the V2 answering process is still one Harbor agent, not 201 isolated model contexts.

For a **separately authorized local model run**, supply original release mounts and run the corresponding model/harness directory’s `run.sh`. The adjacent `config.json` pins the model, harness and effort. Configure the underlying harness per its [Harbor documentation](https://docs.harborframework.com/agents). Model availability depends on the provider and account. V1 also accepts `--case N` in the paper/seed-42 cohort (one trial per question); V2 requires a directory containing only the private, owner-readable `roster.json` and its separately pinned SHA-256:

```sh
benchmarks/copy_trading_modeling/codex+GPT-6.3-Astra-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples \
  --roster /private/approved-roster --roster-sha256 "$APPROVED_SHA256"
```

The launcher builds the local evaluator from tracked source, not the entire working directory. Harbor writes private trial output to `processing/harbor-jobs/` unless `--jobs-dir` is supplied. Inspect `<job>/<trial>/result.json` and the matching `artifacts/evidence/result.json`. A complete score reports scored cases and aggregate simulated P&L. Missing/late decisions cannot pass verification. Keep provider logs, credentials, private roster and per-case data out of published results.

**Kaggle:** this is a local Docker environment, not a registered or hosted Kaggle benchmark. On a supported hosted runner the original Kaggle Datasets belong only in the evaluator container, and the same resource ceilings must be verified there before reporting comparative scores. Do not use local host bind paths or assume a two-container local pass proves hosted dataset delivery, model cancellation, isolated model memory, private artifact retention, or authorized publication. The [hosted admission checklist](../../kaggle-kit/harbor-private-admission.md) remains separate.
