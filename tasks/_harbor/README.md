# Shared Harbor infrastructure

This directory is infrastructure, not a third task. Each task owns its Harbor manifest, MCP adapter and verifier; benchmarks keep only named model/harness entry points and results.

Two containers run while a participant is active: Harbor’s disposable `main` agent and an evaluator-owned `mcp-server` on a private network. ZeroShot shares one MCP container across a single batch; Harbor replaces the Agent and the private role bindings on every trial. Modeling uses one persistent Agent and one evaluator for the whole seeded fit/live session. Only the trusted evaluator receives the read-only shared data and examples. Each fresh logical MCP server receives its task, seed, size and sampling scope at startup and creates its own private roster/evidence receipt; Harbor's Agent gets only its claimed question. Scoring runs in that sidecar **after** Harbor stops the participant. A fresh verifier container then receives only the aggregate result from the sidecar; it never mounts the dataset. Do not expose the sidecar’s port on the host.

### Fixed local execution resources

Both tasks use the same resource ceilings, regardless of the host capacity:

| Container | Stable local image | vCPU ceiling | RAM ceiling |
| --- | --- | ---: | ---: |
| MCP and evaluator (read-only datasets) | `memebench-mcp:local` | 2 | 8 GiB (8192 MiB) |
| Agent | `memebench-agent:<harness>-<source-sha256>` | 1 | 6 GiB (6144 MiB) |
| Separate post-run verifier | Ephemeral | 1 | 1 GiB (1024 MiB) |

Participant and MCP swap ceilings equal their RAM limits (no additional swap).
Harbor's native agent parameters and the Compose container limits agree.
The launcher builds the common Agent runtime with the selected harness layer once per configuration (Simple/Pi share their SDK layer; Codex has its own CLI layer). Each fresh native run binds its existing task descriptor to the complete participant source fingerprint and records the actual image ID. An existing matching local image may be aliased to that source tag; different sources use different tags, and a running peer's old tag is never repointed. Docker shares the identical underlying dependency layers. The launcher verifies that every observed trial used the bound image. Explicit legacy recoveries retain their original image routes. No per-question installs, downloads or image builds. Build and container setup time are separate from Harbor’s 300-second Agent phase. The separate
verifier starts after the participant stops and does not share its budget.

Default standalone runs one trial at a time on a specified host. An explicit
shared-MCP run can overlap one independent ZeroShot Agent and one Modeling
Agent on the same host. Both native Harbor jobs attach to one 2-vCPU/8-GiB
MCP container, with the dataset mounted once and separate task-native service
processes, Docker networks, private roster, evidence and query directories. The lanes can select distinct immutable task examples releases and sizes while sharing one physical dataset container.
Each Agent still has its own 1-vCPU/6-GiB cgroup. The different MCP listener
addresses/isolated networks prevent the agents from connecting across tasks.
No model provider requests pass through that container. An authorized Modeling-only live source update may adopt the existing ZeroShot queue using the tracked shared launcher's takeover option. It archives the exact committed Modeling task package within the existing read-only jobs mount and records the service and image Git pins separately; the existing ZeroShot service, dependencies, image and dataset mounts are not changed. A normal new run uses the freshly built evaluator image. This can share the
MCP CPU and host throughput between jobs; record actual overlap and report
timing as co-located rather than claiming isolated timing equivalence. The launcher stores
`resources.json` with architecture, CPU model, available logical cores,
trial concurrency, exact image IDs, Docker-observed limits, and kernel cgroup limits when
available. A matching resource ceiling does not make different processors
or host workloads equally fast. For comparable timed runs, use the same
host or a qualified comparable environment; control parallelism and report
the harness/model separately. The 300-second ZeroShot and 1800 + 30 × N second
Modeling budgets are wall-clock limits, including provider and tool latency,
not a measure of hardware compute throughput.


Use a Linux Docker host with Compose, Python 3, Git and uv, and run as a normal non-root user with Docker access. Real native
provider egress uses the host's `sudo -n iptables` to scope its own
Docker bridge rules; configure that host access before launching, rather than
altering the benchmark. The [Kaggle starter](https://github.com/Kaggle/kaggle-benchmark-harbor-starter-template)
uses Harbor 0.15.0. Its Python environment also needs PyArrow for trusted
roster checks (Harbor itself does not depend on PyArrow); the verified host
uses PyArrow 27.0.0, while evaluator/Agent image dependencies are declared
separately in their tracked Dockerfiles:

```sh
uv tool install --with 'pyarrow==27.0.0' 'harbor==0.15.0'
```

The Harbor host tool environment is separate from the task MCP runtime. For the ZeroShot transport/projection and Modeling session/history tests on the host, use the project's existing MCP dependency pin in an isolated uv run, rather than importing the task server into Harbor's Python (MCP 2.x changes the low-level server and exception APIs):

```sh
uv run --no-project --python 3.12 \
  --with-requirements tasks/copy_trading_zeroshot/agent/requirements-mcp.txt \
  --with 'pyarrow==27.0.0' --with jsonschema --with Pillow \
  python -m unittest tasks.tests.test_q1_evidence_projection \
    tasks.tests.test_modeling_native tasks.tests.test_modeling_history
```

This tests the same MCP SDK version as the existing task images without changing Harbor's installed dependencies or rebuilding those images. The transport tests intentionally exercise real MCP sessions, not only pure projection functions.

Run from a clean Git checkout at the exact cited release tag or commit, with Docker access (no data or model account needed). The launcher records Git identity and reads committed source to build its images; an exported ZIP/tar without `.git` is not sufficient. See the [repository quickstart](../../README.md#quickstart-no-dataset-or-account) for the checkout command. Add `--dry-run` to either entry for descriptor-only validation without a container or model:

```sh
tasks/_harbor/tests/copy_trading_zeroshot/run.sh --seed 73 --size 3
tasks/_harbor/tests/copy_trading_modeling/run.sh
```

These use invented read-only fixtures, no credentials, model calls or real trades. Historical checked aggregate receipts: [ZeroShot](tests/copy_trading_zeroshot/qualification.json) and [Modeling](tests/copy_trading_modeling/qualification.json). ZeroShot runs a native Harbor dataset job with three distinct synthetic trials by default (true, false and a test-only eight-second timeout). Its normal case manifest retains 300 seconds; the oracle never invokes a model. Modeling exercises one fit and N sequential live decisions (default 200, 1,800 seconds + 30 × N seconds). A single MCP session can advance one ordinal after each durable submission, and the same Agent/local files persist throughout. The linked earlier Modeling qualification predates this seed-split protocol.

### ZeroShot native batch

The normal cohort uses `--seed 42 --size 200 --paper-sample`; `--no-paper-sample` selects all eligible cases rather than the paper subset. pass another integer seed and positive size to select a different deterministic paper-only cohort. Each requested ordinal becomes one native Harbor task generated from the canonical template, and a job dispatches those trials sequentially (`-n 1`, attempts 1, no retries). The released shared data and private roster are mounted read-only only in the MCP sidecar; no dataset is copied for each case. Each Agent receives a fresh context, reads `get_case` and its role-bound MCP observations, and submits one Boolean. The evaluator writes the decision to disk before acknowledging it. Harbor's 300-second Agent phase is the deadline authority; the trusted batch runner uses the phase receipt to classify actual timeouts as skips and rejects unresolved failures. The original `score_run.evaluate` validates a real, complete ledger and sums realized replay P&L, rather than using Harbor's mean reward. Nonstandard seed/size combinations are separate cohorts and must not be pooled into the pinned leaderboard.

Run an actual read-only preflight of the selected release and native taskset without inference:

```sh
benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200 --dry-run
```

The dry run verifies the release, produces a private ordered roster and a hashed taskset plan, and validates every generated native task including its effective instruction hash. Temporary descriptors are removed; no extra repository, data copy or model request is made. `--case N` is reserved for an explicit single synthetic diagnostic.

Real local Agent containers keep only direct provider HTTPS (hostnames declared in each model+Harness configuration and resolved on the host) and their own MCP service. The current Luna subscription entries declare ChatGPT inference and its official OAuth endpoint. Other entries declare their own actual provider gateway. The launcher installs a temporary, job-owned host Docker bridge rule, disables external DNS inside the Agent, and removes its rules at teardown. The provider does not pass through a custom API proxy. This is an IP/port boundary, not a TLS-path firewall: official CDN addresses may be shared, and the task still forbids use of external observations. Other native tools are left in the Harness rather than manually disabled. Each model/harness configuration declares its own native login file, mounted read-only at runtime and copied to its disposable native home before the timed phase. No model requests or credentials go through the MCP/evaluator, and no custom API backend is deployed. Native adapters independently observe only usage and available model/status metadata in job-private bind-mounted logs, also collected by Harbor from the Agent; the trusted evaluator/verifier collects decisions separately. Both the historical relay-based results and earlier direct profit-sign results remain separate cohorts. The task requires use of the provided historical evidence, not external market data.

```sh
benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200
```

Choose the corresponding Pi or Codex SDK directory to change the harness.
The pinned model profiles declare the path of your own existing native
subscription login relative to your home directory (for example
`.pi/agent/auth.json` or `.codex/auth.json`). The configured model must
actually be available to that account, and the login file must be private
(mode 0600 or equivalent). Obtain authorized access to both currently
private Kaggle V1 datasets before downloading; a fork alone does not grant
dataset access. No private host credentials or local patches are distributed.

On this Linux Docker host the Codex SDK uses the disposable outer container for native local tool execution rather than requiring an unsupported nested sandbox. The Agent has only its runtime login and read-only queried evidence, not raw datasets, host directories, Docker socket, or elevated capabilities. Native credentials remain usable inside that disposable Agent; do not treat this as an offline/credential-isolated environment. Build/setup happen outside the timed phase. One batch-owned MCP server is disposed of afterwards, and every ZeroShot question gets a fresh Agent container. No external image registry or account is required. The existing Kaggle Community SDK task is a separate fixed-feature benchmark, not this Harbor job.

### Modeling

Supply the explicitly versioned release mounts and the desired seed and size. Use `--examples-version 1` or `--examples-version 2` when an entry must reject any other numbered release. Current Modeling uses official task V2 at N=500; previous N=200 experiments retain their recorded V1 source. At startup the trusted MCP service computes one cutoff in the middle half of elapsed eligible signal time, then samples its private chronological post-cutoff roster. The host consumes the server admission receipt and builds only Harbor descriptors; the dataset and question bindings never enter the Agent mount. Three Luna Medium configurations connect to their native provider directly within the same persistent fit/live Agent; no per-question restart or manually supplied roster is needed.

```sh
benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/run.sh \
  --shared /path/to/shared --examples /path/to/examples-v2 --seed 42 --size 500
```

The `--paper-sample` / `--no-paper-sample` switch selects the post-cutoff scope without changing the seeded cutoff. The [Modeling task](../copy_trading_modeling/README.md) defines the pre-cutoff history tools, ordering and 30 × N second shared live deadline. Use `--dry-run` for an offline descriptor check, or also pass `--qualify-server-roster` to verify the actual MCP service startup and its authoritative roster receipt without a participant or model. One disposable Agent keeps its /work state for the entire fit/live run; requested historical data is mapped read-only and the evaluator ledger and usage meter persist outside the containers.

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
provider and verifier receipts, and generates tasks only for missing ordinals within the same directly connected protocol.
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

#### Reviewed undelivered read-only pages

A positively evidenced native MCP connection failure may have completed an
idempotent read-only history/replies request without delivering its result
to the participant. A nonempty audit is **not** sufficient for recovery:
the explicit review must independently reproduce every original page's
arguments, issued sample and decision-time boundary, projection, row count,
bytes and SHA-256, and verify the original failed native trace has no
submitted decision, local execution or delivered result for that batch.
The original failed attempt and its actual provider usage remain separate.

Use a separate compatible Python environment for this **model-free**
verification (the Harbor CLI environment may have another MCP version).
For the current evaluator, the required MCP and PyArrow versions are
specified in `tasks/copy_trading_zeroshot/agent/requirements-mcp.txt`
and `tasks/_harbor/Dockerfile`. Use those pinned requirements, not the
Harbor CLI's versions. For a previously reviewed job, reproduce the recorded
Python version and complete package-version inventory in its private
`reviewed-readonly-page-executor.json`; it also binds the exact requirement
and Dockerfile hashes. The environment is an independent deterministic
verifier, not a second model or evaluator service.

```sh
# In a clean checkout with the original job and its pinned read-only data:
export MEME_READONLY_REPLAY_PYTHON=/path/to/compatible/venv/bin/python
"$MEME_READONLY_REPLAY_PYTHON" -m tasks._harbor.provider_recovery /path/to/original/native-job \
  --tool-transport --replay-undelivered-pages /path/to/shared /path/to/examples
# For an existing exact page review without an executor receipt, bind it
# once instead of rewriting either immutable original review or replay:
# "$MEME_READONLY_REPLAY_PYTHON" -m tasks._harbor.provider_recovery /path/to/original/native-job --bind-replay-executor
```

Only after the explicit reviewed source transition, use the ordinary shared
coordinator with `--zero-resume`, the original `--shared-image-source`,
and `--dry-run --qualify-server-roster` to admit the remaining independent
ordinals. On a retired physical evaluator boundary the original immutable
MCP and Agent images and recorded kernel resource limits must match.
Qualification and actual resume both rerun the tracked page verifier in
the configured interpreter, compare its byte-exact results and executor
fingerprint, and reject absent or different dependencies, source, audit,
or accepted lineage. An actual authorized launch uses the same command
without the two dry-run flags and an exclusive dispatch marker; it cannot
retry an already-accepted ordinal or a previously consumed reviewed fault.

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

The optional paper reference appendix is part of the same effective instruction for every Harness; it quotes the authors' templates unchanged as examples that the participant may ignore, not enforced roles or strategies. The earlier incomplete P&L-v1 and P&L-v2 groups were retired at the owner's request; completed prior groups remain separate historical evidence. The authoritative task instruction is each task's Harbor instruction.md. Harbor passes its exact rendered UTF-8 text to the model/Harness through its native handoff without silently substituting another task prompt. Current ZeroShot runs record paper-aligned-copy-pnl-v5-zeroshot-initial-metadata; dynamic Modeling records paper-aligned-copy-pnl-v6-modeling-dynamic-t and the rendered SHA-256; the native first-message receipt must match on successful answers. Original paper role guidance is retained as optional research leads, not mandatory strategy. The objective is simulated realized copy-trade USD P&L, not profit-sign classification. The current wording presents the owner's copy-trading request and replay rules without prescribing a prediction or trading strategy.

`local-query-artifact-native-direct-pnl-v5` supplies common initial signal metadata and uses native direct provider access and the paper-aligned common P&L objective. Earlier `local-query-artifact-native-direct-v3` profit-sign runs, `local-query-artifact-native-v2` relay-based results and inline-page experiments remain separate historical cohorts, not resumable or interchangeable with the new runs. Start each of the three configurations
from the same seed and size. Harbor keeps one MCP container for a batch and a
fresh disposable Agent per independent case; the Agent's native analysis environment
contains Python/NumPy/pandas/scikit-learn/SQLite.

Both tasks deliver available original launch metadata and the observed entry price directly in each signal. The optional small verified historical launch supplement is fingerprinted as an evaluator-only source input, never an Agent file or an enumerable candidate list; original shared release data are unchanged. Its SHA-256 is recorded in the plan and evaluator receipt. The bound decision-time MCP serves ordinary small statistics inline and writes long history pages (or separate chart PNGs) in a case-local read-only `/query` mount, returning paths, columns, count and pagination metadata rather than full histories in model context. Agents choose their own local analysis in `/work`, which is discarded
after the trial. The evaluator holds only the datasets and grading state. The Agent receives its case's requested files and the configured native runtime login; there is no host socket. Real native providers require outbound network access. Query counts/byte sizes/argument pagination and hashes are
retained, raw files are removed at the trial boundary.

Pi uses its native session compaction, retry, cache and local coding defaults;
Codex uses its normal native tools and defaults within the outer Docker boundary;
Simple remains an explicit reference Responses loop, with a local shell tool. The
native provider connection is owned by the benchmark adapter, not Harbor or the MCP. The common wall-clock deadline, Boolean answer schema, read-only evidence and 1/6 + 2/8 CPU/GiB resource envelope remain unchanged. Simple and Pi record actual wire-level terminal model/usage where exposed by their SDK; Codex SDK records native turn aggregates and requested model, not fabricated HTTP calls, provider-returned model or per-request cache rates when unavailable.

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

### Shared MCP for two task kinds

For a co-located run on a 4-CPU host, use the tracked queue launcher with
a new common output directory. For example, the six core Luna Medium
configurations can be queued in two lanes:

```sh
tasks/_harbor/run_shared.sh --jobs-dir processing/harbor-jobs/shared-example \
  --zero benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium \
  --zero benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium \
  --zero benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium \
  --modeling benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium \
  --modeling benchmarks/copy_trading_modeling/pi-agent-session+GPT-6-Luna-Medium \
  --modeling benchmarks/copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium \
  --shared /path/to/shared --examples /path/to/examples-v1 \
  --modeling-examples /path/to/examples-v2 \
  --seed 42 --zero-size 200 --modeling-size 500 --paper-sample
```

Each fresh logical server independently admits its seeded roster before any timed Agent trial. Add `--dry-run --qualify-server-roster` to the shared command (using one canonical profile per lane) to verify actual read-only inputs and server-authored admissions in one physical MCP without a model call.

When Modeling is finished, use `--zero-peer` **instead of** `--modeling`
to run a second independent ZeroShot queue concurrently on the same MCP.
Its output and PID receipts are under `zero-peer/` and `zero-peer.*.pid`.
Both queues use the normal ZeroShot entry and separate job IDs, rosters,
network attachments and service state; neither shares an Agent session.

Repeat the lane options for any desired supported profiles. Registered
Q1–Q3 arm directories (such as `experiments/Q1-mcp-ablation/no-comments`)
also work for either lane using their task-specific existing `run.sh` and
fixed seed-42 paper 200 cohort. Repeating a normal benchmark directory
creates an independent new job for an authorized Q4 repetition.
Each lane runs its normal entries sequentially; the two lanes share the evaluator
container. Add `--dry-run` to validate actual rosters and native descriptors
without starting models or containers. The coordinator creates the private
output root, records its source and status, and cleans up its own shared MCP
container and anchor after both lanes return. No external orchestration
script, custom API proxy or private patch is required. At an authorized natural
arm boundary, after retiring the previous coordinator, a still-running peer
can be adopted with `--adopt-zero-pid`, `--adopt-modeling-pid`, or
`--adopt-zero-peer-pid` and the
existing shared name/image commit and job root. Only the other lane gets
new entries; the active peer and physical MCP are unchanged. To recover
independent unanswered ZeroShot cases, `--zero-resume` gives only the first
primary ZeroShot benchmark entry the exact prior native job.

Each job starts/stops only its own native MCP process
and private network. The shared container stays attached to a dedicated inert
internal primary network throughout its lifetime, so Docker accepts new lane
networks after an earlier job is removed. No Agent joins this anchor. The outer
owner stops the shared container and removes its anchor only after both queues end. The source tree and common shared/examples mount must remain
the same for the entire shared run. Individual ZeroShot case containers still
rotate independently, while Modeling keeps one session. The isolated
synthetic qualification `tasks/_harbor/tests/run_shared.sh OUTPUT` uses no models;
pass `--zero-peer` as its second argument to qualify two ZeroShot lanes instead. The [checked mixed-mode receipt](tests/shared-qualification.json) records the actual two-lane resource and verifier results.
