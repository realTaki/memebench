# Copy-trading-v2

A historical replay task, separate from [**Copy-trading-zeroshot**](../copy_trading/README.md). V2 provides one fit stage of up to **30 minutes**, then **one shared five-minute window for all 200 chronological signals**. ZeroShot retains five minutes **per question**. Neither task places real trades.

The evaluator pins the historical cutoff, data mounts, and exact roster independently of the participant. In the fit stage, call `fit_history` with `offset: 0` and follow `next_offset` to read a fixed, paginated sample of SOL swap history. Each row contains the recorded time and block, wallet and token addresses, buy/sell direction, and native SOL and token amounts. The evaluator selects the sample independently of the upcoming signals: seven ten-minute excerpts ending at the cutoff and at the same time on the preceding six days, with evenly spaced observations if an excerpt is oversubscribed. The default cap is 1,792 rows (up to 4,096 at the evaluator's configuration), at most 32 per page and two requests per page. No alternate address, time, offset granularity, or field projection is accepted. Both swap coordinates must be strictly before the cutoff; the tracked mint's launch must also precede the swap by recorded time and block.

This is an event-time replay, not a reconstruction of what a real user could see at a historical instant. The fit data has no labels, USD conversions, off-chain quotes, outcome eligibility, or live roster. At least one history page must be read before `seal_fit`. The fit state is a bounded JSON object, written and synced privately before live tools open. Every live response carries a readback of that same sealed state. Each bound session exposes one signal at a time; answer with a strict Boolean on its issued ordinal. An expired connection cannot answer the next signal.

The shared live deadline starts when the evaluator returns the first valid signal. The first signal must be ready within the original fit window, so the combined wall-clock budget cannot exceed 35 minutes. Retries and later signals do not reset it. All 200 decisions must be durable strictly before the deadline; late and incomplete runs cannot be scored. The trusted replay computes only aggregate simulated economics after it verifies the complete ledger and fitted state. Final V1 labels and returns remain evaluator-only. The current chronological roster comes from the eventually reconciled release, so emitted scores are conditional on that cohort, not an all-signal live trading estimate. It is not a ZeroShot leaderboard entry.

### Trusted evaluator intake

From the pinned checkout, use the original separate read-only shared and examples mounts plus an owner-only pre-approved roster and a digest stored outside the roster itself:

~~~sh
python -m tasks.copy_trading_v2.intake \
  --roster <private-roster.json> --roster-sha256 <approved-digest> \
  --shared <original-shared-mount> --examples <original-task-mount>
~~~

Toronto evaluator-owned local verification requires the explicit `--local-fixture` option. This command only verifies the roster and timing contract; it does not run inference, score, upload, or modify Kaggle.

For a trusted runner, call `resolve_mounts`, `load_roster`, and `Session.from_release` with a fresh evaluator-only output directory. History is held outside the participant process and is selected from the pinned shared trading and launch files, independently of the examples mount. Create one `create_stage_server` connection for fit and a new scoped connection for each live case; never mount its datasets, files, or scoring object into the answering process. The outer host must enforce cancellation at `Session.deadline()` and terminate non-cooperative children. Call `verified_receipt()` before the separate trusted `score()` step. A failed or restarted run must start fresh; this reference does not resume or waive a deadline.

The repository ships evaluator intake and the MCP state machine. Before claiming a hosted result, validate private mount/retention behavior, an external hard watchdog, and fit-to-live persistence on that host. Passing local contract checks does not constitute a hosted run or a model score.

### Kaggle hosted integration and acceptance

The tracked [Kaggle export](../../kaggle-kit/build_task.py) builds ZeroShot
only. `python kaggle-kit/build_v2_source.py <new-owner-private-source.tar>`
exports the committed V2 source and hashes without a model, data, or a Kaggle
request. This source package is not a provider task or score. For an admitted host, [the separate V2 entry](hosted_task.py) builds
one ordinary `@kbench.task` around the genuine Session. It registers no task
at import and starts no run or upload. The task factory disables task export;
without an injected, owner-admitted `PrivateHost` it stops before fit or model
calls. A bound task runs once; fit and all live cases use one Session. The
binding supplies a trusted parent ID, an evaluator-owned read-only release
factory, and a supervised stage driver. A separate guard must enforce and drain
the driver at the actual deadline. Do not treat a request timeout, future
cancellation, or a background thread as proof the participant stopped.

The [official SDK task and prompting API](https://github.com/Kaggle/kaggle-benchmarks/blob/ci/user_guide.md)
supports multiple calls within a single task and callable tool bridges. A
deployment adapter must bridge only the two current stage MCP tools through an
isolated worker, not hand the participant a Python callback with evaluator file
access. For live phase the first returned MCP signal starts the shared clock;
the driver observes `deadline()` as it transitions from handoff time to that
one live deadline. The same sealed fit state is read back for every live
case. Keep the original private mounts, scope state, per-case state digest and
case-ID binding, and enforce the transport watchdog independently. The SDK
[documents its dataset evaluation timeout as failure marking, not thread
termination](https://github.com/Kaggle/kaggle-benchmarks/blob/ci/src/kaggle_benchmarks/tasks.py#L216-L228).
No admitted Kaggle driver/host, approved mounts, cancellation proof or private
run retention is supplied by this checkout. Enable `retain_private_raw` only
after the evaluator verifies retention and isolation on the actual host.

For the linked SDK revision, [the serializer](https://github.com/Kaggle/kaggle-benchmarks/blob/ci/src/kaggle_benchmarks/kaggle/serialization.py#L131-L161)
derives raw `pyRunId` from the task name and run ID; the
[run context module](https://github.com/Kaggle/kaggle-benchmarks/blob/ci/src/kaggle_benchmarks/contexts.py)
is internal, so verify this hook against the installed SDK before enabling a
host. A 200-row `Task.evaluate(...)` job is not a V2 run:
[Kaggle's mapping notes](https://github.com/Kaggle/kaggle-benchmarks/blob/ci/atif_mapping.md#45-dataset-evaluation)
describe independent sibling runs/IDs and completion-order collection. Keep
the original provider `.run.json` and the evaluator's separate
`hosted-evidence.json`; correlate by exact `pyRunId` (raw `id` if not emitted)
and roster-bound case IDs, never filenames, shared display labels or result
order. ATIF/`TrialResult` files are optional conversions, not original
receipts, runtime clocks or evidence of Harbor execution.

After the raw parent file is closed, compare the two private evidence sources
with separately recorded file and roster digests. Custody both file digests
as one same-execution pair in a fresh private run directory. A provider
`pyRunId` like `Run #1` can recur in a fresh process; it is not global proof
that two files were produced together.

~~~sh
python -m tasks.copy_trading_v2.hosted_receipt \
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
