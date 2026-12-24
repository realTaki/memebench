# Shared Harbor infrastructure

This directory is infrastructure, not a third task. Each task owns its Harbor manifest, MCP adapter and verifier; benchmarks keep only named model/harness entry points and results.

Two containers run while a participant is active: Harbor’s disposable `main` agent and an evaluator-owned `mcp-server` on a private network. ZeroShot shares one MCP container across a single batch; Harbor replaces the Agent and the private role bindings on every trial. Modeling uses one persistent Agent and one evaluator for the whole seeded fit/live session. Only the latter receives read-only mounts of the shared data and examples (and V2’s private roster). Scoring runs in that sidecar **after** Harbor stops the participant. A fresh verifier container then receives only the aggregate result from the sidecar; it never mounts the dataset. Do not expose the sidecar’s port on the host.

### Fixed local execution resources

Both tasks use the same resource ceilings, regardless of the host capacity:

| Container | Stable local image | vCPU ceiling | RAM ceiling |
| --- | --- | ---: | ---: |
| MCP and evaluator (read-only datasets) | `memebench-mcp:local` | 2 | 8 GiB (8192 MiB) |
| Agent | `memebench-agent:simple`, `:pi`, `:codex` | 1 | 6 GiB (6144 MiB) |
| Separate post-run verifier | Ephemeral | 1 | 1 GiB (1024 MiB) |

Participant and MCP swap ceilings equal their RAM limits (no additional swap).
Harbor's native agent parameters and the Compose container limits agree.
The launcher builds the common Agent runtime with the selected harness layer once per configuration (Simple/Pi share their SDK layer; Codex has its own CLI layer). Each harness has its own stable local tag; Docker shares the identical underlying dependency layers. It reuses the selected image throughout a batch. No per-question installs, downloads or image builds. Build and container setup time are separate from Harbor’s 300-second Agent phase. The separate
verifier starts after the participant stops and does not share its budget.

Run one trial at a time on a specified host. The launcher stores
`resources.json` with architecture, CPU model, available logical cores,
trial concurrency, exact image IDs, Docker-observed limits, and kernel cgroup limits when
available. A matching resource ceiling does not make different processors
or host workloads equally fast. For comparable timed runs, use the same
host or a qualified comparable environment; control parallelism and report
the harness/model separately. The 300-second ZeroShot and 1800 + 30 × N second
Modeling budgets are wall-clock limits, including provider and tool latency,
not a measure of hardware compute throughput.


Use Docker with Compose and the [Kaggle starter](https://github.com/Kaggle/kaggle-benchmark-harbor-starter-template)'s Harbor version: `uv tool install 'harbor==0.15.0'`. Run from the checkout with existing Docker access:

```sh
tasks/_harbor/tests/copy_trading_zeroshot/run.sh --seed 73 --size 3
tasks/_harbor/tests/copy_trading_modeling/run.sh
```

These use invented read-only fixtures, no credentials, model calls or real trades. Historical checked aggregate receipts: [ZeroShot](tests/copy_trading_zeroshot/qualification.json) and [Modeling](tests/copy_trading_modeling/qualification.json). ZeroShot runs a native Harbor dataset job with three distinct synthetic trials by default (true, false and a test-only eight-second timeout). Its normal case manifest retains 300 seconds; the oracle never invokes a model. Modeling exercises one fit and N sequential live decisions (default 200, 1,800 seconds + 30 × N seconds). A single MCP session can advance one ordinal after each durable submission, and the same Agent/local files persist throughout. The linked earlier Modeling qualification predates this seed-split protocol.

### ZeroShot native batch

The normal cohort uses `--seed 42 --size 200 --paper-sample`; `--no-paper-sample` selects all eligible cases rather than the paper subset. pass another integer seed and positive size to select a different deterministic paper-only cohort. Each requested ordinal becomes one native Harbor task generated from the canonical template, and a job dispatches those trials sequentially (`-n 1`, attempts 1, no retries). The released shared data and private roster are mounted read-only only in the MCP sidecar; no dataset is copied for each case. Each Agent receives a fresh context, reads `get_case` and its role-bound MCP observations, and submits one Boolean. The evaluator writes the decision to disk before acknowledging it. Harbor's 300-second Agent phase is the deadline authority; the trusted batch runner uses the phase receipt to classify actual timeouts as skips and rejects unresolved failures. The original `score_run.evaluate` validates a real, complete ledger and sums realized replay P&L, rather than using Harbor's mean reward. Nonstandard seed/size combinations are separate cohorts and must not be pooled into the pinned leaderboard.

Run an actual read-only preflight of the selected release and native taskset without inference:

```sh
benchmarks/copy_trading_zeroshot/codex+GPT-6.3-Astra-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200 --dry-run
```

The dry run verifies the release, produces a private ordered roster and a hashed taskset plan, and validates every generated native task. Temporary descriptors are removed; no extra repository, data copy or model request is made. `--case N` is reserved for an explicit single synthetic diagnostic.

The ZeroShot Agent's network remains internal. The local Luna Medium harnesses use an evaluator-owned relay fixed to the original subscription Responses endpoint; the Agent has no external route or generic proxy. The sidecar records actual provider-returned model and aggregate usage without retaining requests, token headers, or response text. Reuse the existing user-authorized OAuth login (Pi for Simple/Pi, Codex for Codex SDK), mounted read-only at runtime; there is no API-key fallback. Other real profiles require their own qualified provider path. Exact Luna receipt and native phase/verifier coverage are required before publishing a result.

```sh
benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200
```

Choose the corresponding Pi or Codex SDK directory to change the harness. In a disposable Linux Docker environment where unprivileged nested bwrap is not supported, the Codex SDK uses its documented outer-container sandbox mode. The Agent has no owner OAuth file, datasets, host filesystem mounts, Docker socket, elevated capabilities or external default route. Only the job-owned evaluator mounts the existing Codex OAuth file read-only and supplies the OAuth header to the one fixed provider endpoint. The CLI uses a non-secret local relay marker, not a paid API key. This is a distinct transport/isolation treatment from host-native bwrap; report it explicitly. Use the same local host and fixed CPU/RAM; build/setup and credential preflight happen outside the answer clock. The data and compact trusted receipt directory are mounted; the MCP server lasts one batch and is disposed of afterwards. Every question starts a fresh Agent container; Docker removes it after the trial. No external image registry/account is needed. The existing Kaggle Community SDK task is a separate fixed-feature benchmark, not this Harbor job.

### Modeling

Supply the original release mounts and the desired seed and size. The trusted runner computes one cutoff in the middle half of elapsed eligible signal time, and samples a private chronological post-cutoff roster. Three Luna Medium native configurations use the same fixed subscription relay and same persistent fit/live Agent; no per-question restart or manually supplied roster is needed.

```sh
benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200
```

The `--paper-sample` / `--no-paper-sample` switch selects the post-cutoff scope without changing the seeded cutoff. The [Modeling task](../copy_trading_modeling/README.md) defines the pre-cutoff history tools, ordering and 30 × N second shared live deadline. Use `--dry-run` to verify this exact roster and the native descriptor without model calls. One disposable Agent keeps its /work state for the entire fit/live run; requested historical data is mapped read-only and the evaluator ledger and usage meter persist outside the containers.

The launcher builds the local evaluator from tracked source, not the entire working directory. Harbor writes private trial output to `processing/harbor-jobs/` unless `--jobs-dir` is supplied. Inspect `<job>/<trial>/result.json` and its matching sidecar evidence. A ZeroShot job also writes `batch-plan.json`, `resources.json`, private roster/decision receipts, and `batch-result.json`. Only a complete, unique ordered ledger is eligible for aggregate replay; explicit Harbor deadline timeouts are skips, while infrastructure or provider failures prevent a formal score. Modeling receives no aggregate score for an incomplete or late ledger. Keep provider logs, credentials, private roster and per-case data out of published results.

**Kaggle:** this is a local Docker environment, not a registered or hosted Kaggle benchmark. On a supported hosted runner the original Kaggle Datasets belong only in the evaluator container, and the same resource ceilings must be verified there before reporting comparative scores. Do not use local host bind paths or assume a two-container local pass proves hosted dataset delivery, model cancellation, isolated model memory, private artifact retention, or authorized publication. The [hosted admission checklist](../../kaggle-kit/harbor-private-admission.md) remains separate.

### Resume an interrupted ZeroShot cohort

Keep the original native job (including its private roster and saved evidence).
For a repair that changes only orchestration, not the task, model or scoring rules,
use the same explicit model/harness, seed and cohort size and add:

```sh
benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200 \
  --resume /path/to/original/native-job
```

The resume preflight reproduces the full pinned roster byte-for-byte, checks the
configuration and reviewable infrastructure-only commit difference, validates
each original timely sealed decision against its native phase, resource,
provider and verifier receipts, and generates tasks only for missing ordinals.
A sealed answer requiring verifier recovery blocks duplicate inference rather
than being silently reissued. A consumed participant/model attempt that has
not produced a valid Boolean is an explicit no-answer ($0 skip), distinct
from a native deadline timeout and from positively evidenced provider/MCP/runner
infrastructure failure. The original unanswered sidecar record and native
verifier are retained, without synthesizing a false submitted Boolean. Bounded,
redacted adapter diagnostics determine whether an error needs infrastructure
recovery. An ambiguous historical attempt can be classified conservatively
only by an explicit owner review pinned to its original artifact hashes; the
ledger preserves this uncertainty, any original native exception, and the
actual provider consumption. No second answer chance is given. Each resumed segment has its own execution
commit and native artifacts; final replay uses the original release and
preserves per-case execution lineage. A partial or mixed/unverified ledger
does not produce a final cohort score.

For an explicitly authorized unattended Luna ZeroShot job, add
`--recover-provider-failed` to the Harbor run command. This is a host-side
recovery only: a verified upstream HTTP 200 failed terminal with no submitted
decision, no trial timeout, no MCP failure and no known authorization, quota or
nontransient error may restart its original ordinal once. The failed attempt
and its available usage are retained separately. A repeat of the same ordinal,
a different unresolved failure or a quota/authentication rejection stops the
job for diagnosis. Native tool use, model transport defaults, and the 300-second
answer clock are unchanged. Provider error codes are retained as bounded enums
only, not messages or credentials.

### Native local-data evaluation protocol

`local-query-artifact-native-v2` is a separate ZeroShot evaluation protocol. The
previous inline-page/native-settings-disabled experiments are diagnostic only,
not comparable or resumable as this cohort. Start each of the three configurations
from the same seed and size. Harbor keeps one MCP container for a batch and a
fresh disposable Agent per independent case; the Agent's native analysis environment
contains Python/NumPy/pandas/scikit-learn/SQLite.

The bound decision-time MCP executes only explicitly requested pages. It writes
JSONL pages (or separate chart PNGs) in a case-local read-only `/query` mount and
returns paths, columns, count and pagination metadata, not raw rows in the model
context. Agents choose their own local analysis in `/work`, which is discarded
after the trial. The evaluator holds the dataset and original login; no data mount
other than that case's requested files, credential, host socket or Internet is
exposed to the Agent. Query counts/byte sizes/argument pagination and hashes are
retained, raw files are removed at the trial boundary.

Pi uses its native session compaction, retry, cache and local coding defaults;
Codex uses its normal native tools and defaults within the outer Docker boundary;
Simple remains an explicit reference Responses loop, with a local shell tool. The
HTTP-only fixed subscription relay uses streaming responses rather than WebSocket
transport, and refuses a different model/effort or further external calls after
an actual authentication/rate-limit rejection. The common wall-clock deadline,
Boolean answer schema, read-only evidence, and 1/6 + 2/8 CPU/GiB resource envelope
remain unchanged. Actual provider terminal events record model, request IDs,
input/output tokens, and cached input tokens when reported (not zero when absent).

### Recover a stalled evaluator without changing a scored deadline

The native Harbor 300-second Agent phase is the sole scored deadline. Internal
MCP HTTP reads do not impose an earlier 120-second cutoff. Per-case sanitized
query dispatch/completion/failure timestamps and actual provider receipts make
transport faults distinguishable from model non-answers. If requests remain
unfinished at collected teardown, or the next pre-Agent activation fails, the
job-owned MCP is restarted at most once before that next timed phase; healthy
trials retain the same evaluator process. Lifecycle recovery is recorded in the
job's private evidence, and `python -m tasks._harbor.recovery_probe` (using the
pinned Harbor Python) uses
only a synthetic fixture with no model or credential. A consumed, unsealed
attempt is rerun only under an explicit hash-bound infrastructure review; its
original usage remains a separate diagnostic aggregate. Sealed answers never
receive a second chance.

The three role servers share one evaluation reader. Their data reads are
serialized across roles because a shared ParquetFile and its lazy caches
cannot be used concurrently; model and agent work remain parallel. Record
query dispatch, execution start, and completion separately. For a
reproducible zero-model check of an observed query schedule, use
`python -m tasks._harbor.query_concurrency_probe --shared <release> --examples <examples> --roster <roster.json> --case <ordinal> <query-events.jsonl>`.
It replays the overlapping requests through the actual disposable Agent and
persistent MCP containers, requiring a response for every query and a single
active reader. The original scored 300-second deadline is unchanged.

### Native local-tool diagnostic trace

New native runs collect the small, best-effort Agent-originated
`artifacts/agent/native-tools.jsonl` through Harbor before teardown, including
partial traces on failures or timeouts. Tool start/end identifiers, execution
time, actual reported exit/error, safe command/argument shape and working
directory class, output byte counts, bounded-prefix SHA-256 hashes, error
categories and allowlisted scalar summaries are diagnostic only. The trace
never contains raw prompts, model reasoning, arbitrary command literals,
credentials or transaction rows. Pi and Codex expose combined output, so
separate stdout/stderr remain null when not reported. Missing terminal events,
unknown exit codes, truncated SDK output or a trace limit are not proof of a
successful command. The raw Agent artifact is not trusted scoring evidence.
No tool response, prompt, phase deadline, data access, or scorer is changed;
old experiments do not gain retroactive traces.
