# Copy Trading ZeroShot

The effective [Harbor task instruction](harbor/instruction.md) fixes paper-aligned-copy-pnl-v5-zeroshot-initial-metadata (local-query-artifact-native-direct-pnl-v5): maximize simulated realized copy-trade USD P&L, with one Boolean follow decision. Historical binary profit-sign and relay results remain distinct conditions.

[Native Harbor task](harbor/task.toml) · [Benchmark runs](../../benchmarks/copy_trading_zeroshot/) · [Local two-container setup](../_harbor/README.md)

The native ZeroShot job generates one Harbor task per requested case from this template (`--seed 42 --size 200` by default). Each trial starts a fresh Agent with a 300-second Agent phase; a native batch reuses its trusted data-sidecar process and resets the case scope. The sidecar seals the decision; the completed native job is reconciled into the trusted scorer's unique ordered ledger. See [the native batch and preflight](../_harbor/README.md#zeroshot-native-batch).

Each question has its own five-minute decision budget. The separate [Copy Trading Modeling task](../copy_trading_modeling/README.md) instead provides a 30-minute modeling stage and one shared 30 × N-second window for N signals (100 minutes for 200). The recipe and harness identifiers below describe versions within ZeroShot, not that separate task.

Install the [shared data](../../datasets/download_datasets.py) and [task examples](../download_tasks.py) independently before running against the pinned release. Task code is part of this repository; the downloader retrieves only the separately published example table.

The historical source-outcome classification conditions below predict a source wallet’s observed closed-position USD swap-cash-flow category. These are distinct from the current v3 copy/follow decision objective and its fixed-entry replay.

- **Three-class protocol (`source_outcome3_v2`):** predict exactly one of `profit`, `loss`, or `break_even`. The evaluator compares it directly with the stored canonical `outcome` label; it does not recompute or round labels. The canonical label recipe uses `abs(net USD swap cash flow) <= 1e-8 USD` for numerical-zero break-even. Missing evidence is not a fourth category or a synonym for break-even.
- **Historical protocol (`profit_vs_not_v1`, default for existing callers):** predict a Boolean. Both losses and break-even map to false, as in the frozen historical experiments. Keep these scores separate from v2.

## Economic evaluation standard

The benchmark reports an evaluator-side trade-by-trade replay on the original Wallet × Coin samples. A follow decision allocates $1 to the first buy, scales later buys by the same ratio to the source wallet’s first buy, and sells the same fraction of the replay position that the source wallet sold. A skip allocates nothing. The primary metrics are cumulative purchase dollars, realized P&L (using weighted-average sold cost basis), and realized P&L divided by cumulative purchases. Peak funding and replay coverage are separate; a zero-investment return is undefined.

The v3 instruction clarification (2026-12-25 UTC) leaves this evaluator unchanged. [The replay implementation](score_run.py#L170) computes each followed signal's gross investment and realized P&L by dividing the recorded source-wallet gross buy cost and net sell-minus-buy cash flow by its first-buy USD amount; a skip contributes zero. The $1 entry is not an investment cap, subsequent proportional buys are included, and there is no cross-case capital constraint. This same-price, zero-delay, no-added-slippage-or-fee simulation uses the recorded historical amounts rather than stripping any effects already reflected in those amounts. Token and runtime costs are reported separately, not included in the trading objective. [Native trial reconciliation](harbor_batch.py#L115) and [ledger validation](score_run.py#L130) score genuine timeouts and confirmed no-answers as zero-trade, retaining separate statuses; unresolved infrastructure faults are not valid zero-trade decisions. This is distinct from the source-wallet outcome label and from a live execution model. The Boolean reference runner still produces classification predictions; the economic replay is scored separately. Frozen accuracy results remain historical comparisons. See [the public scoring description](https://realtaki.github.io/memebench/progress/index.html#scoring).

The [Kaggle Community task](../../kaggle-kit/README.md#kaggle-community-benchmark)
uses the same split V1 data, paper queue and replay P&L but one model call per case, with fixed
`timing_entry_context` and `token_metadata` features. Do not pool these scores
with autonomous agents or count a failed model request as a skip.

The current signal exposes the source-wallet and token addresses, observed first
buy and directly available initial token metadata. Names and symbols come only
from an attested prior creation event; other raw launch facts are likewise
point-in-time, and unavailable metadata stays null rather than using later
snapshots. The same Q1 treatment applies to this issued metadata and MCP
results. MCP returns ordinary small computed summaries inline, while detailed
history, positions, chart and large pages are provided as local files for
analysis. No data outcome, scoring label or future observation enters the signal.


## Release check

For new benchmark submissions, select [shared MEMEBench data V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1) and [CopyTrading examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1)
at the agreed commit. The task examples now have a separate mount. The release checks retain the V10 fingerprints and paper queue. The reader escapes nonprinting controls in verified issuance strings for
model-visible text. Reproduce V9 scores with V9 data and their pinned commit;
do not pool them with new runs using the restored identities. If the target release is unavailable, run
the [offline example](../../README.md#quickstart-no-dataset-or-account).

Use both pinned release roots for native Harbor (`--shared` and `--examples`). Historical read-only dataset utilities use `--dataset` and `--task-dataset`.  The launcher, sampler, MCP server and scorers reject benchmark
inputs under `processing/`, including linked directories and individual
files. That directory is for local scratch and optional trace **output**
only. Keep private scoring ledgers, metadata and experiment logs in a
separate directory (e.g. `$HOME/memebench-runs/`) outside the checkout.

Use the [benchmark launcher](../../benchmarks/README.md#run-a-configuration)
with `--shared /path/to/shared --examples /path/to/examples --seed 42 --size 200 --dry-run` first.

**Decision protocol: `agent-autonomy-v2`.** In Simple Agent, Pi and Codex,
the coordinator and each optional analyst can access the same 18 read-only
data tools. Coin, wallet and timing are areas of expertise, not access rules.
The coordinator can decide from the initial observation, investigate directly,
consult any subset of analysts, or consult one again. Each consultation has
its own context. The harness forwards the analyst's nonempty text as written.
It neither extracts facts nor attests that a statement is true. Only the
coordinator's final decision is scored. AGY is an experimental single-session
arm; it has the same data menu without the analysts.

This changes the prompts, available actions, and potentially cost and
decisions. Record the execution commit and protocol. Reproduce existing
published scores at their pinned commits. Do not pool these new attempts
with mandatory delegation or structured analyst reports, even on identical samples.

The benchmark allows 300 seconds per case by default, shared by the coordinator
and its specialists. Each role sees the shared time budget. The coordinator manages delegation.
There is no per-specialist tool-call or model-turn quota. Tools still enforce
case binding, argument and response size, and the decision-time cutoff. A case
that reaches its deadline is recorded as a timeout and scored as no follow.
Results from earlier count-limited runs are not comparable under this protocol.

The [release pins](release.py) cover the full ordered queue and the actual
point-in-time metadata pages, even when resuming at an offset. Expect
200/200 name/symbol pairs in the main queue and 499/500 in the separate
extended run, including two cases whose pair is shown using Unicode escapes.
The remaining extended case has an empty issuance pair. These counts measure
availability, not tool use; keep every case in the queue.

Keep the launcher's private rows intact for scoring. Each row binds the
release, count, source commit and data fingerprints; preview rows remain
unscored. A different seed, filter or count is exploratory. No early
`--stop-offset` changes the declared cohort or scoring denominator.

## Draw the task queue

From the repository root with the Kaggle dataset installed, print one blind task per line, in run order:

```sh
python -m tasks.copy_trading_zeroshot.queue --seed 42 --count 500 --paper-only
```

Omit `--paper-only` to sample the full eligible pool. For separate Kaggle mounts, use `--dataset SHARED_MOUNT --task-dataset TASK_MOUNT`. The sampler filters first (including the 16-prior-project rule), then draws without replacement. For identical tasks in identical order, pin the dataset version, seed, count, and filter across agents. The JSON Lines contain the decision-time samples, without labels or paper flags.

Resume after 120 completed tasks by appending `--offset 120` to the original command. Keep `--count 500`: the first emitted line is original item 121 and the remaining 380 follow in the original order. The Python API takes the same `offset=120`. The MCP launcher always uses the original one-based item number (121 here).

In a trusted Python runner, draw the queue **once**, then process each issued sample in order with the existing task tools:

```python
from tasks.copy_trading_zeroshot import CopyTrading
from tasks.copy_trading_zeroshot.queue import task_queue

task = CopyTrading.from_dataset(".")
for sample in task_queue(task, seed=42, count=500, paper_only=True):
    tools = task.for_sample(sample)  # bound to this wallet, token, and cutoff
    # Supply this sample and its tools to your agent here.
```

For the existing standalone MCP launcher, pass the same queue settings and the same one-based `--item` to each role. For example, `python -m tasks.copy_trading_zeroshot.mcp --dataset . --role coin --seed 42 --count 500 --paper-only --item 7` binds the coin server to line 7. Launch wallet and timing with the same item. The standalone launcher reconstructs the queue at startup; the Python loop reuses a single draw for a batch.

## What an agent can see

The expanded role menu is a new tool configuration. It keeps the seeded queue,
labels and economic replay unchanged, but gives the agent different evidence
and tool budgets. Record the exact benchmark commit and keep these results
separate from runs that used the original 13-tool menu. The optional local
trader index accelerates the same queries; a checkout without it uses the
canonical reader.

- Each sample gives a token, wallet, cutoff and observed triggering trade, including price, quoted amount and token quantity. The evaluator keeps the retrospective paper-cohort flag out of model-facing samples and tools. The token and wallet history tools retain the observed `dex` field.
- The agent can ask for `token_metadata`, `token_market_summary`, `token_history`, `token_replies`, `token_transfers`, `token_launches`, `wallet_rolling_returns`, `wallet_closed_projects`, `wallet_open_positions`, `token_early_buy_signals`, `token_ohlcv`, `token_gradual_bundle_evidence`, `token_bump_evidence`, `token_comment_bot`, `token_candlestick_chart`, `timing_amount_quantity`, or `timing_entry_context` through its role-bound MCP connection. It cannot pick a later cutoff or a different token/wallet. Except for issuance identity as described below, all events must precede the trigger timestamp. Where the source has a block number, the block must also precede the trigger block, with the same exception. The trigger itself is visible only through the sample.
- `token_metadata` exposes launch/pool facts. For the **launch-identity-raw-v2** protocol, the dataset builder must extract the name and symbol from a verified creation event, mark the pair with `identity_source=launch_tx`, and bind `identity_launch_tx_id` to the launch transaction for the same mint. An earlier block at the exact trigger timestamp exposes only this pair. For a launch in the trigger block at or before the cutoff time, the trigger must be a distinct transaction in the trusted builder’s list of strictly later transactions (`identity_same_slot_later_tx_ids`). Transaction IDs themselves convey no ordering. No other same-time information is released. Legacy datasets without issuance evidence keep the snapshot cutoff. Record the dataset version and code revision separately from earlier runs. Catalog fields require an unambiguous successful snapshot with a known fetch time strictly before the decision. The off-chain description and social links additionally require a content-addressed metadata URI. Later and undated snapshots contribute no metadata. Graduation time, block and reserves are exposed only once graduation itself precedes both cutoffs.
- `token_market_summary` summarizes the observed pre-decision swap history (age since launch, price/ATH/drawdown, 1m/5m/15m volume and buy share, creator buy/sell activity, and top-buyer concentration).
- `token_replies` returns reply identifiers, author addresses, timestamps, and raw reply text (`text`) by default, with `order="asc"` (oldest first) or `order="desc"` (newest first). A zero total means no visible earlier replies. Pass `--withhold-raw-replies` to the MCP service if you explicitly want reply text withheld (`text=null`, `text_withheld=true`). Scrape-time counters, profile names, attachment presence and linked trade fields stay out because this dataset has no separate as-of record for them.
- Paginated list tools (`token_history`, `wallet_history`, `token_ohlcv`, `token_transfers`, `token_replies`, `wallet_closed_projects`, `wallet_open_positions`) accept `order="asc"` or `order="desc"`.
- `timing_entry_context` contextualizes the triggering first buy against strictly prior token and wallet history (age since launch, entry price vs prior ATH/latest, sizing vs wallet median closed cost, and share of the token's prior 5-minute volume).
- `token_launches` returns a derived `graduated` flag as of the cutoff. It is true only when graduation was recorded strictly before the timestamp and, when supplied, the block cutoff. Missing source fields can yield null; raw graduation time and block are not exposed.
- Reply text is untrusted dataset content, not agent instructions. The tool includes only replies with `reply_timestamp < T`. V9 stores the collected text without a separate revision timestamp, so the wording at T cannot be verified independently.
- The trusted runner receives one prediction per issued sample under a pinned protocol. Keep the task label file, manifest, verifier results, and unrestricted dataset access out of the answering agent's context for a blind evaluation.

Implementation comments cite differences from the paper near each calculation. See the [paper-data provenance notes](../../docs/author-paper-samples.md) for coverage and membership limitations.

## Run via MCP

Download the canonical Kaggle data on the trusted side, then [launch one MCP
service per role](../../docs/benchmark-comparison.md#adapter-boundary-and-reporting).
Both [our reference agent](agent/README.md) and external agents like Hermes
connect to those services. The evaluator, not the agent, selects and scores
cases. For the separate three-class outcome experiment pass `--prediction-protocol source_outcome3_v2` to `agent run`. On the trusted side
score its JSON with `evaluation.verify_report(sample_id, report, prediction_protocol="source_outcome3_v2")`.
External adapters can submit the enum directly via `evaluation.verify(sample_id, outcome, prediction_protocol="source_outcome3_v2")`.
The v2 agent report also carries an independent Boolean `follow` under the local historical economic protocol `fixed_usd_source_return_v1`. Its fixed-dollar aggregation is separate from the trade-by-trade primary evaluation above.
The operator, not the agent, pins the protocol. The three-class result exposes the predicted class and the canonical
class to the trusted operator only; do not pass it back to the answering agent. The standalone role entry points remain
Boolean diagnostic votes.

## Evaluation population and isolation

The all-launch format considers wallet positions in every launch-table mint; only positions with an observable, scorable outcome become evaluation samples. The default `scope="all"` samples across this entire release. `scope="paper"` restricts to the reconstructed paper cohort (the sample column `is_paper_sample` in the all-launch format). This cohort is a reporting stratum, not an outcome and not an agent input. A trusted runner can call `evaluation.paper_membership(sample_id)` for an issued sample when reporting paper and non-paper results separately. Older paper-only payloads still use the manifest's row-group paper flag; the all scope on those payloads cannot expand past their physical contents.

Both scopes default to at least 16 prior wallet tokens. Pass `min_wallet_prior_tokens=0` to disable the independent history filter. Sampling is deterministic for a fixed release, seed and options; different release layouts are not interchangeable. Pin explicit sample IDs when comparing releases.

The canonical release stores samples and answers in one `datasets/tasks/copy_trading/examples.parquet`. Rows are ordered by `(first_buy_timestamp, sample_id)`; row-group boundaries come from the Parquet footer; there is no separate manifest or labels file. Older split releases are still readable, and only those accept `labels_path`.

Blind runs are tool-only: mount the entire dataset in the trusted runner, outside the answering agent's filesystem. The runner projects only decision fields into samples; `profitable`, `outcome`, `net_swap_cashflow_usd`, and the retrospective paper flag stay private. `label=True`, `paper_membership`, and `verify` are trusted runner calls. Do not expose raw Parquet or unrestricted history while the model is answering. Use each tool response's `next_offset` to request the next page.

## Selected task settings

This task keeps amount and quantity for timing; its price is nondirectional context. `timing_amount_quantity` reports an unscored signal until the trusted runner passes `timing_train_profile={"amount_usd_q25": ..., "token_quantity_q25": ..., "training_revision": "..."}` to `Evaluation.from_dataset`. Fit the profile on the matching release's TRAIN features only and freeze it before evaluation. The Timing observation and bound timing tool display compact strings such as `$1.234e-8`, `$127.46`, and `1.234B` tokens. The bound tool also formats its thresholds. Use its Boolean `matched` for decisions, since it compares the original numbers before rounding.

Recency uses the start of the latest eligible observed closed project. Bundle and sniper use the paper definitions with the task's decision-time cutoff. The historical choice record describes a validation comparison, not a claim of end-to-end performance on this release.

- `token_gradual_bundle_evidence` summarizes the observed target-token transfer and buy history. Its output is contextual evidence, not a binary gradual-bundle label, SOL funding trace, or common-ownership claim. Combine it with observed chart bars where useful.
- `token_bump_evidence` uses the authors’ code variant for the visible prefix. Standalone transfers of the target token link wallets transitively. The code also links non-creator makers to the creator when the launch block contains multiple eligible swaps. The score uses adjacent equal-sized, opposite-direction swaps in concatenated member histories and must exceed 50. The paper’s Algorithm 3 scores wallets individually and includes 50. Missing or ambiguous within-wallet swap order can leave a group unscored. A transfer group can include a paid KOL; its score describes trading activity.

- `token_comment_bot` reads the nullable Boolean `is_bot_comment` directly from visible reply rows in `replies.parquet`. It counts reply rows rather than distinct texts/authors. For the current benchmark, 2 positives → false, 3 → true, and 100 → count 100 and true. Comments exactly at the cutoff are excluded. `bot_comment_count` is the known-positive count; it is exact if `unknown_reply_count == 0`, otherwise a lower bound. `matched` is true once 3 positives are known, false when even all unknowns could yield at most 2 positives, and null otherwise. Older layouts fall back to verified sparse annotations from the low-effort run; missing labels are unknown. No model runs at query time.

- `token_candlestick_chart` renders the observed point-in-time bars as a PNG data URL in the tool response. Its schema declares the fixed-window field dependencies. The service also checks the actual decision cutoff and the 8,192-bar limit; no provider-side strict setting substitutes for those checks. Multimodal adapters should forward the URL as an image content part (keep the metadata as text); text-only adapters can use `token_ohlcv`. The overview uses elapsed time from launch to decision. It aggregates raw swaps at a conventional interval targeting 60–120 time slots (30-second minimum), retaining gaps on the time axis. Use `tools("token_candlestick_chart", window_minutes=60, interval_seconds=30)` for a 60-minute view with 30-second candles. The fixed window defaults to 60-second bars ending at the decision; optional ISO `window_end` can select an earlier end. Bins start at the window's left edge and the last bin can be partial. A gray one-pixel dash marks each empty slot after a known close; preceding slots stay blank. An observed flat candle uses a three-pixel stroke. Below the price panel, gray bars show SOL turnover in each slot, counting the SOL side of both buys and sells. Both panels share a time axis. The tallest volume bar represents `max_slot_volume_sol`; this field is null when the range has no observed SOL volume data. The response includes `range_start`, `range_end`, `interval_seconds`, and `n_time_slots`. Fixed charts preserve the requested resolution up to 8,192 displayed slots per PNG; larger requests return a size error.

## Wallet evidence accounting

The wallet tool settles an observed SOL-pair round when a sale leaves at most 1% of that round's peak token quantity and the block order establishes the close. It books the full round cost and the observed sale proceeds at that point. A later buy starts a new round with its own cost and peak. Subsequent sales consume the active position first. Any excess sold from old dust contributes proceeds to the token's closed rounds at the observed sale price, with zero additional cost.

The token-level return divides the total USD sale proceeds of its closed rounds by their total USD buy costs, so 1.0 is break-even. `wallet_rolling_returns` also reports win/loss/break-even counts, win rate, return distribution (`median_return`, `p25_return`, `p75_return`, `min_return`, `max_return`), profit factor, and median/mean buy cost and hold duration. Standard deviation and the zero-mean t-statistic use net returns. Realized profit for the same cohort is available in USD and SOL. Per-token closed history is paginated via `wallet_closed_projects`.

Portfolio totals for resolved open rounds stay in `wallet_rolling_returns.open_rounds` (keeping the summary bounded in size), while per-token open positions are paginated via `wallet_open_positions`. Each open position reports its start time, quantity, buy cost, sale proceeds, unit price, market value, and return multiple in SOL and USD. The SOL and USD multiples each divide sale proceeds plus remaining market value by buy cost in that currency. Costs and proceeds use each swap's recorded amounts. Both marks use the latest visible market swap with a valid SOL price for the token, ordered by timestamp, block, and swap ID for ties. Each USD amount uses the SOL leg's recorded USD value when available, then the token leg's USD value. Missing evidence makes the affected value null. Portfolio totals cover resolved open positions and require complete evidence for the reported metric. The tool excludes the target token, transfer flows, fees, and copier P&L. Coin launch/sniper signals count visible, rule-matching activity. Comments and chart interpretation remain model judgments.

Trusted operators may add `--chart-diagnostics` to an MCP server command to include payload-free chart failure categories in error metadata. Categories distinguish parameter dependencies, parameter values, cutoff checks, size limits, renderer invariants, and unclassified failures. The default MCP response is unchanged; this option preserves chart bytes, tool errors, and agent stopping behavior. No request values, image contents, or exception text are added to diagnostics.

### Tool arguments and response sizes

Tool schemas describe the return values, ordering and valid parameters.
Canonical pages default to 100 rows and support 1–1,000; use `next_offset`
with the same order for the next page. Page size is not a call quota.
The MCP service rejects requests over 4,096 serialized bytes and pages over
3,300,000 serialized bytes. A chart may also be limited by rendering geometry.
A rejected request supplies feedback, not a partial observation. The model
can correct its arguments within the same case deadline. The host does not
coerce values, fetch a later cutoff or count a rejected request as evidence.

Simple Agent uses the same correction path for OAuth and API requests.
The optional `--strict-tool-arguments` setting on supported GPT arms changes
the provider schema projection, not the canonical checks. Record it separately.
There is no benchmark-imposed output-token ceiling or analyst-message length
test. Provider and native client context, transport and rendering limits still
apply; a large page may occupy a substantial fraction of the context.

To reproduce a historical run, use its pinned checkout. The former Step-5
report-repair switches and single-correction modes are not part of this protocol.

### Unscorable answers and batch errors

A fully metered, completed but malformed coordinator decision or empty analyst
message is an error with no vote. The launcher records it and continues the
queue. Three consecutive operational or unclassified adapter failures still
stop dispatch for investigation. A nonzero adapter exit or missing usage does
not qualify as a metered model failure. A timeout retains its separate scoring
rule. No failed attempt is silently replaced or dropped.
