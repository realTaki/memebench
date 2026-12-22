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
