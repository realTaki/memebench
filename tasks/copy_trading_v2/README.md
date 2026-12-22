# Copy Trading V2

A historical replay task, separate from **Copy Trading ZeroShot**. V2 provides one fit stage of up to **30 minutes**, then **one shared five-minute window for all 200 chronological signals**. ZeroShot retains five minutes **per question**. Neither task places real trades.

The evaluator pins the historical cutoff, data mounts, and exact roster independently of the participant. Fit tools can read recorded on-chain event times and blocks strictly before both cutoff coordinates; this baseline does not give the model historical outcome labels or assert that off-chain data was published at the recorded event time. The fit state is a bounded JSON object, written and synced privately before live tools open. Every live response carries a readback of that same sealed state. Each bound session exposes one signal at a time; answer with a strict Boolean on its issued ordinal. An expired connection cannot answer the next signal.

The shared live deadline starts when the evaluator returns the first valid signal. The first signal must be ready within the original fit window, so the combined wall-clock budget cannot exceed 35 minutes. Retries and later signals do not reset it. All 200 decisions must be durable strictly before the deadline; late and incomplete runs cannot be scored. The trusted replay computes only aggregate simulated economics after it verifies the complete ledger and the fitted state. It is not a ZeroShot leaderboard entry.

### Trusted evaluator intake

From the pinned checkout, use the original separate read-only shared and examples mounts plus an owner-only pre-approved roster and a digest stored outside the roster itself:

~~~sh
python -m tasks.copy_trading_v2.intake \
  --roster <private-roster.json> --roster-sha256 <approved-digest> \
  --shared <original-shared-mount> --examples <original-task-mount>
~~~

Toronto evaluator-owned local verification requires the explicit `--local-fixture` option. This command only verifies the roster and timing contract; it does not run inference, score, upload, or modify Kaggle.

For a trusted runner, call `resolve_mounts`, `load_roster`, and `Session.from_release` with a fresh evaluator-only output directory. Create one `create_stage_server` connection for fit and a new scoped connection for each live case; never mount its datasets, files, or scoring object into the answering process. The outer host must enforce cancellation at `Session.deadline()` and terminate non-cooperative children. Call `verified_receipt()` before the separate trusted `score()` step. A failed or restarted run must start fresh; this reference does not resume or waive a deadline.

The repository ships evaluator intake and the MCP state machine. Before claiming a hosted result, validate private mount/retention behavior, an external hard watchdog, and fit-to-live persistence on that host. Passing local contract checks does not constitute a hosted run or a model score.
