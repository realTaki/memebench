# Copy Trading Modeling

[Native Harbor task](harbor/task.toml) · [Benchmark runs](../../benchmarks/copy_trading_modeling/) · [Local two-container setup](../_harbor/README.md)

A historical replay task, separate from [**Copy Trading ZeroShot**](../copy_trading_zeroshot/README.md). Modeling provides one fit stage of up to **30 minutes**, then **one shared five-minute window for all 200 chronological signals**. ZeroShot retains five minutes **per question**. Neither task places real trades.

Install [shared data](../../datasets/download_datasets.py) and the [existing ZeroShot examples release](../download_tasks.py) independently. The Modeling evaluator reuses these two read-only inputs and requires an owner-provided private roster; no separate Modeling dataset is published.

The evaluator pins the historical cutoff, data mounts, and exact roster independently of the participant. In the fit stage, call `fit_history` with `offset: 0` and follow `next_offset` to read a fixed, paginated sample of SOL swap history. Each row contains the recorded time and block, wallet and token addresses, buy/sell direction, and native SOL and token amounts. The evaluator selects the sample independently of the upcoming signals: seven ten-minute excerpts ending at the cutoff and at the same time on the preceding six days, with evenly spaced observations if an excerpt is oversubscribed. The default cap is 1,792 rows (up to 4,096 at the evaluator's configuration), at most 32 per page and two requests per page. No alternate address, time, offset granularity, or field projection is accepted. Both swap coordinates must be strictly before the cutoff; the tracked mint's launch must also precede the swap by recorded time and block.

This is an event-time replay, not a reconstruction of what a real user could see at a historical instant. The fit data has no labels, USD conversions, off-chain quotes, outcome eligibility, or live roster. At least one history page must be read before `seal_fit`. The fit state is a bounded JSON object, written and synced privately before live tools open. Every live response carries a readback of that same sealed state. Each bound session exposes one signal at a time; answer with a strict Boolean on its issued ordinal. An expired connection cannot answer the next signal.

The shared live deadline starts when the evaluator returns the first valid signal. The first signal must be ready within the original fit window, so the combined wall-clock budget cannot exceed 35 minutes. Retries and later signals do not reset it. All 200 decisions must be durable strictly before the deadline; late and incomplete runs cannot be scored. The trusted replay computes only aggregate simulated economics after it verifies the complete ledger and fitted state. Final V1 labels and returns remain evaluator-only. The current chronological roster comes from the eventually reconciled release, so emitted scores are conditional on that cohort, not an all-signal live trading estimate. It is not a ZeroShot leaderboard entry.

### Trusted evaluator intake

From the pinned checkout, use the original separate read-only shared and examples mounts plus an owner-only pre-approved roster and a digest stored outside the roster itself:

~~~sh
python -m tasks.copy_trading_modeling.intake \
  --roster <private-roster.json> --roster-sha256 <approved-digest> \
  --shared <original-shared-mount> --examples <original-task-mount>
~~~

Toronto evaluator-owned local verification requires the explicit `--local-fixture` option. This command only verifies the roster and timing contract; it does not run inference, score, upload, or modify Kaggle.

For a trusted runner, call `resolve_mounts`, `load_roster`, and `Session.from_release` with a fresh evaluator-only output directory. History is held outside the participant process and is selected from the pinned shared trading and launch files, independently of the examples mount. Create one `create_stage_server` connection for fit and a new scoped connection for each live case; never mount its datasets, files, or scoring object into the answering process. The outer host must close admission at `Session.deadline()` and terminate non-cooperative children. Require `verified_receipt()` and one isolated scorer receipt before accepting an aggregate; the local fixture's direct `Session.score()` path is not the hosted scorer. Failed or restarted runs start fresh and cannot borrow a deadline.

The repository ships evaluator intake and the MCP state machine. Before claiming a hosted result, validate private mount/retention behavior, an external hard watchdog, and fit-to-live persistence on that host. Passing local contract checks does not constitute a hosted run or a model score.

### Kaggle hosted integration and acceptance

**Hosted execution is disabled in this release.** The [V1 Kaggle notebook
export](../../kaggle-kit/build_task.py) runs ZeroShot only. The
[V2 task factory](hosted_task.py) admits only the hash-pinned `MockedChat` and
synthetic evaluator with the official SDK `0.6.3` `InMemoryClient` in an
isolated local `TESTING` process. Importing it performs no task registration or
upload; passing a `PrivateHost`, granting credentials, or changing environment
flags does not enable a hosted run. Use the [offline operator kit](../../kaggle-kit/compatibility/README.md)
to check SDK compatibility, not hosted admission.

#### Operator handoff

1. From the clean official checkout, build the source-only artifact in an
   owner-private directory with `python kaggle-kit/build_v2_source.py --expect-commit "$APPROVED_COMMIT" "$PRIVATE_OUTPUT/copy-trading-v2-source.tar"`.
   Verify its manifest and separately pin the original shared and examples
   mounts, exact chronological roster, and proposed task version and model.
   This export neither attaches data nor schedules Kaggle work. The operator
   prepares the deployment; if new authorization is necessary, the owner only
   signs in or approves the specific private workload in the official Kaggle
   flow. No terminal commands or pasted secrets are needed from the owner.
2. Before requesting a real run, demonstrate the missing hosted driver and
   finalization on the actual target with a benign fixture: one `Task.run()`
   parent, at most 30 minutes of fit and a single shared 300-second window for
   all 200 decisions, with no evaluation-data rows. Bridge only the current
   two stage tools. An external supervisor closes admission at the live
   deadline and drains the participant; the isolated scorer sees a frozen
   exact decision ledger and returns one verified aggregate receipt only
   after all 200 decisions are timely. Verify private output retention and
   disable retries that could exceed the shared window. SDK timeouts alone
   [do not reap a running worker](https://github.com/Kaggle/kaggle-benchmarks/blob/v0.6.3/src/kaggle_benchmarks/tasks.py#L235-L246).
3. Confirm the hosted termination path separately with the
   [operator cancellation adapter](../../kaggle-kit/compatibility/hosted_cancellation/README.md).
   Bind the numeric `run_id` from the same successful schedule response,
   never the local `pyRunId`. Only `active_terminated_count == 1` for that
   exact singleton, observed within the separate externally bounded grace,
   acknowledges termination of a running Kaggle session. Use approved,
   bounded external transport; keep its timing in the controller's own
   monotonic clock domain. That ACK says nothing about
   upstream inference or charges stopping. Until the hosted driver, scorer,
   and the required provider-level guarantees are verified, keep submission
   and production inference disabled. Do not score late work or turn a
   missing ACK into success.

The [v0.6.3 serializer](https://github.com/Kaggle/kaggle-benchmarks/blob/v0.6.3/src/kaggle_benchmarks/kaggle/serialization.py#L142-L170)
derives `pyRunId` from the task name and local run ID. The
[run context hook](https://github.com/Kaggle/kaggle-benchmarks/blob/v0.6.3/src/kaggle_benchmarks/contexts.py#L104-L106)
is internal; verify it against the installed SDK. A 200-row `Task.evaluate(...)`
job [fans out to independent runs](https://github.com/Kaggle/kaggle-benchmarks/blob/v0.6.3/src/kaggle_benchmarks/orchestration/scheduling.py#L72-L95).
Keep the original provider `.run.json` and the evaluator's separate
`hosted-evidence.json`; correlate by exact `pyRunId` (raw `id` if not emitted)
and roster-bound case IDs, never filenames, shared display labels or result
order. Bind both to the separately recorded external hosted run ID.
ATIF/`TrialResult` files are optional conversions, not original receipts,
runtime clocks or evidence of Harbor execution.

After the raw parent file is closed, compare the two private evidence sources
with separately recorded file and roster digests. Custody both file digests
as one same-execution pair in a fresh private run directory. A provider
`pyRunId` like `Run #1` can recur in a fresh process; it is not global proof
that two files were produced together.

~~~sh
python -m tasks.copy_trading_modeling.hosted_receipt \
  --raw-run <owner-private-parent.run.json> --raw-run-sha256 <raw-receipt-digest> \
  --ledger <evaluator-private-hosted-evidence.json> --ledger-sha256 <host-ledger-digest> \
  --roster <owner-private-roster.json> --roster-sha256 <approved-roster-digest>
~~~

The evaluator creates the evidence file once, from observed MCP issue and
durable commit times, before run persistence; it does not reconstruct a
deadline from late/reordered provider rows. Its 200 hashed roster identities
contain one parent and one state reference for issued cases. A confirmed live
watchdog expiry keeps the timed-out slot, if issued, and accounts for the
unissued tail without inventing an issue timestamp;
it exits without scoring. Failures before the first valid signal do not have
a valid live ledger. Offline exit 0 means the two receipts reconcile with
200 timely durable decisions; exit 1 preserves an accounted timeout without
a score; exit 2 means inconsistent/unavailable evidence. The verifier does
not run models, compute scores, read outcome data or establish host isolation.
Keep both run evidence files owner-private, and publish only authorized
aggregate results after independent hosted isolation, hard-stop, and
fit-to-live evidence is accepted.

### Optional native Linux worker boundary

`LinuxScorerBoundary` in `hosted_isolation.py` is a local owner-driver building
block, not a Kaggle hook. It starts one pinned Python worker in a fresh
Bubblewrap namespace for every fit or live scope. Use
`supervise_participant(stdin_fd=..., stdout_fd=...)` with the evaluator's
directional protocol pipes. The local watchdog owns process-tree termination
and reaping under the Session deadline. The worker is PID 1 of its new PID
namespace, so a worker exit also tears down remaining namespace processes.
The worker sees only its sealed script,
the small system Python runtime, synthetic devices, private scratch memory,
and the pipes. The evaluator checkout, raw data, home, environment, filesystem
configuration, and host network are not mounted or passed through. An
unsupported or failing sandbox stops the run, with no direct Python fallback.

Set participant and scorer scripts by independently approved SHA-256s. Set the
fixed scorer inputs to owner-only snapshots: labels, a scoring artifact, and
optionally a score-only credential if the scoring environment provisions one.
Use `None` for that field when the scorer needs no credential. Do not put
keys in the participant shim, generated source package, argv, or inherited
environment. `launch_scorer()` opens the configured file descriptors only after
one fit and 200 live worker scopes finish and the Session verifies all 200
timely durable decisions and the original fit seal. Labels (at most 16 MiB),
artifact (4 MiB), and optional credential (16 KiB) are copied to independent,
SHA-verified, write-sealed memory, not mounted from mutable host inodes.
The original file must remain unchanged while its snapshot is read. A sealed
snapshot of that exact Session's decisions is the fourth read-only file.
The boundary offers no path or credential argument to the participant. The owner must
reap the scorer, validate its aggregate output, and keep it off the participant
channel. No score is delivered for an incomplete, cancelled, or tampered run.

This boundary was implemented for a pinned Linux Python runtime on arm64 or
x86-64 with Bubblewrap and kernel file seals. Check the actual target kernel,
toolchain, worker runtime/dependency closure, and no-egress permissions before
considering a hosted profile. Local isolation and descendant reaping are not
evidence that an external provider stops a remote in-flight model request.

### Binding an SDK candidate's tools

The Kaggle 0.6.3 [candidate prompt API](https://github.com/Kaggle/kaggle-benchmarks/blob/v0.6.3/src/kaggle_benchmarks/actors/llms.py)
takes synchronous Python callables, not an MCP server object. On an
operator-supplied, authenticated MCP channel **already bound to just this
stage**, use `bind_kaggle_tools(session, portal, "fit")` or
`bind_kaggle_tools(session, portal, "live", ordinal=n)` from
`kaggle_tools.py`. Use the resulting list as the actor's `tools=` argument.
The synchronous SDK thread must differ from the AnyIO portal thread that owns
the initialized ClientSession. The fit tools expose history and accept a
JSON-encoded object for the one-time seal; the live tools expose the current
signal and accept one Boolean decision. A successful terminal call or an
indeterminate MCP error closes that binding. Continue with a fresh connection
to the evaluator's next stage, not a re-used registry or an automatic retry.

This adapter does not start the model, supply a credential, or admit a
provider. In particular a Kaggle model proxy request can outlive a local
timeout; a task-run cancellation acknowledgment is not an acknowledgment
from the individual inference provider. A local scorer sandbox does not
prove that separate mounts or processes are available in a hosted notebook.
Keep those host admission gates in force.
