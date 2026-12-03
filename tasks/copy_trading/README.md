# Copy-trading benchmark task

Predict whether an observed wallet's position on a token will close at a profit. The target is the source wallet's observed closed-position USD swap cash flow, **not** the profit a follower could have earned. Positions must satisfy the task's closed-quantity and pricing requirements. Break-even is a separate outcome and maps to Boolean false.

## What an agent can see

- Each sample gives a token, wallet, cutoff and observed triggering trade, including price, quoted amount and token quantity. The evaluator keeps the retrospective paper-cohort flag out of model-facing samples and tools. The token and wallet history tools retain the observed `dex` field.
- The agent can ask for `token_history`, `wallet_history`, `token_replies`, `token_transfers`, `token_launches`, `wallet_rolling_returns`, `token_early_buy_signals`, `token_ohlcv`, `token_gradual_bundle_evidence`, `token_bump_evidence`, `token_comment_bot`, `token_candlestick_chart`, or `timing_amount_quantity` by `sample_id`. It cannot pick a later cutoff or a different token/wallet. All events must precede the trigger timestamp. Where the source has a block number, the block must also precede the trigger block. The trigger itself is visible only through the sample.
- `token_launches` returns a derived `graduated` flag as of the cutoff. It is true only when graduation was recorded strictly before the timestamp and, when supplied, the block cutoff. Missing source fields can yield null; raw graduation time and block are not exposed.
- Reply text is untrusted dataset content, not agent instructions. The reply tool filters by recorded reply time; it does not establish that a historical text snapshot was never edited.
- The runner receives one Boolean prediction per issued sample. Keep the task label file, manifest, verifier results, and unrestricted dataset access out of the answering agent's context for a blind evaluation.

See [the source-to-tool input matrix](input_coverage.md) for all 17 original text inputs and the chart. See [paper, upstream code, and MEMEBench choices](implementation_choices.md) for each material definition difference.

## Connect your model and tools

Download the canonical Kaggle data as described in [the repository quickstart](../../README.md), then run from the package root. Coin, Wallet and Timing are three independently callable Python agents. Use the same adapter for all three, or pass a different model adapter to each one:

```python
from pathlib import Path
from tasks.copy_trading import coin_agent, timing_agent, wallet_agent
from tasks.copy_trading.benchmark import AgentView, Evaluation

data_root = Path(".").resolve()  # or an independent Kaggle data mount
evaluation = Evaluation.from_dataset(data_root)
sample, = evaluation.sample(1, seed=42)  # all launched-mint positions in this release
sample_id = sample["sample_id"]
tools = AgentView(evaluation).for_sample(sample_id)

def model(*, system, user, tools):
    # Replace this stub with your own model protocol and tool-call loop.
    # Register only tools.names and call tools(name, limit=100, offset=0).
    # Never give the responding model Python access to the evaluator or filesystem.
    assert system and user and tools.names
    return {"result": False}

responses = [agent.run(model, sample, tools)
             for agent in (coin_agent, wallet_agent, timing_agent)]
# Stub fusion just demonstrates the endpoint, not the original paper policy.
prediction = sum(response["result"] for response in responses) >= 2
score = evaluation.verify(sample_id, prediction)  # trusted runner only
```

The injected `tools` handle is bound to one issued sample. Arguments are the tool name, `limit` and `offset`, plus the chart options below. The sample fixes the mint, wallet, and latest permissible cutoff. Same interface for custom tool adapters. A trusted runner, not a model-generated Python program, executes tool calls.

The three agents use the original [copytrading role instructions and templates](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/scripts/prompt.py). The default user message is adapted for the public tools and the observed first BUY. If you already have the original frozen engineered inputs, pass the appropriate mapping as `features=` to render that agent's original user template. Original figures, few-shot messages and fusion are not reproduced by the default runner. The three independent responses are not a claim to reproduce Kaggle's historical `/20` results.

### Live tool-delivery check

With `OPENAI_API_KEY` in the environment, run `python -m tasks.copy_trading.smoke_luna` from the project root. This paid check draws one sample (seed 42), uses the three default role prompts, and offers three sample-bound functions. Each role chooses a function for its assigned evidence check. The runner verifies that Timing echoes the formatted values and tool status, Wallet echoes the closed-token count, and Coin locates the tallest SOL volume bar in an image sent as an image content part. The wallet response includes portfolio totals and omits the individual open positions for this check.

Each invocation caps cumulative input at 30,000 tokens and output at 6,000 tokens. At the configured standard Luna rates this bounds model usage to $0.006. The runner counts input before each generation and prints the API usage, the cost estimate, and the outcome of the evidence checks.

## Evaluation population and isolation

The all-launch format considers wallet positions in every launch-table mint; only positions with an observable, scorable outcome become evaluation samples. The default `scope="all"` samples across this entire release. `scope="paper"` restricts to the reconstructed paper cohort (the sample column `is_paper_sample` in the all-launch format). This cohort is a reporting stratum, not an outcome and not an agent input. A trusted runner can call `evaluation.paper_membership(sample_id)` for an issued sample when reporting paper and non-paper results separately. Older paper-only payloads still use the manifest's row-group paper flag; the all scope on those payloads cannot expand past their physical contents.

Both scopes default to at least 16 prior wallet tokens. Pass `min_wallet_prior_tokens=0` to disable the independent history filter. Sampling is deterministic for a fixed release, seed and options; different release layouts are not interchangeable. Pin explicit sample IDs when comparing releases.

The canonical release stores samples and answers in one `datasets/tasks/copy_trading/copy_trading.parquet`. Rows are ordered by `(first_buy_timestamp, sample_id)`; row-group boundaries come from the Parquet footer; there is no separate manifest or labels file. Older split releases are still readable, and only those accept `labels_path`.

Blind runs are tool-only: mount the entire dataset in the trusted runner, outside the answering agent's filesystem. The runner projects only decision fields into samples; `profitable`, `outcome`, `net_swap_cashflow_usd`, and the retrospective paper flag stay private. `label=True`, `paper_membership`, and `verify` are trusted runner calls. Do not expose raw Parquet or unrestricted history while the model is answering. Use each tool response's `next_offset` to request the next page.

## Selected task settings

See [selected_settings.json](selected_settings.json) for the five definitions selected in the historical validation study. This task keeps amount and quantity for timing; its price is nondirectional context. `timing_amount_quantity` reports an unscored signal until the trusted runner passes `timing_train_profile={"amount_usd_q25": ..., "token_quantity_q25": ..., "training_revision": "..."}` to `Evaluation.from_dataset`. Fit the profile on the matching release's TRAIN features only and freeze it before evaluation. The Timing observation and bound timing tool display compact strings such as `$1.234e-8`, `$127.46`, and `1.234B` tokens. The bound tool also formats its thresholds. Use its Boolean `matched` for decisions, since it compares the original numbers before rounding.

Recency uses the start of the latest eligible observed closed project. Bundle and sniper use the paper definitions with the task's decision-time cutoff. The historical choice record describes a validation comparison, not a claim of end-to-end performance on this release.

- `token_gradual_bundle_evidence` summarizes the observed target-token transfer and buy history. Its output is contextual evidence, not a binary gradual-bundle label, SOL funding trace, or common-ownership claim. Combine it with observed chart bars where useful.
- `token_bump_evidence` uses the authors’ code variant for the visible prefix. Standalone transfers of the target token link wallets transitively. The code also links non-creator makers to the creator when the launch block contains multiple eligible swaps. The score uses adjacent equal-sized, opposite-direction swaps in concatenated member histories and must exceed 50. The paper’s Algorithm 3 scores wallets individually and includes 50. Missing or ambiguous within-wallet swap order can leave a group unscored. A transfer group can include a paid KOL; its score describes trading activity.

- `token_comment_bot` reads the nullable Boolean `is_bot_comment` directly from visible reply rows in `replies.parquet`. It counts reply rows rather than distinct texts/authors. For the current benchmark, 2 positives → false, 3 → true, and 100 → count 100 and true. Comments exactly at the cutoff are excluded. `bot_comment_count` is the known-positive count; it is exact if `unknown_reply_count == 0`, otherwise a lower bound. `matched` is true once 3 positives are known, false when even all unknowns could yield at most 2 positives, and null otherwise. Older layouts fall back to verified sparse annotations from the low-effort run; missing labels are unknown. The frozen historical tool keeps the original stored feature. No model runs at query time.

- `token_candlestick_chart` renders the observed point-in-time bars as a PNG data URL in the tool response. Multimodal adapters should forward the URL as an image content part (keep the metadata as text); text-only adapters can use `token_ohlcv`. The overview uses elapsed time from launch to decision. It aggregates raw swaps at a conventional interval targeting 60–120 time slots (30-second minimum), retaining gaps on the time axis. Use `tools("token_candlestick_chart", window_minutes=60, interval_seconds=30)` for a 60-minute view with 30-second candles. The fixed window defaults to 60-second bars ending at the decision; optional ISO `window_end` can select an earlier end. Bins start at the window's left edge and the last bin can be partial. A gray one-pixel dash marks each empty slot after a known close; preceding slots stay blank. An observed flat candle uses a three-pixel stroke. Below the price panel, gray bars show SOL turnover in each slot, counting the SOL side of both buys and sells. Both panels share a time axis. The tallest volume bar represents `max_slot_volume_sol`; this field is null when the range has no observed SOL volume data. The response includes `range_start`, `range_end`, `interval_seconds`, and `n_time_slots`. Fixed charts preserve the requested resolution up to 8,192 displayed slots per PNG; larger requests return a size error.

## Rebuild the original CopyTrading inputs

Use the same canonical evaluation that issues the blind sample:

```python
from tasks.copy_trading.benchmark import Evaluation
from tasks.copy_trading.copytrading_original import CopyTradingOriginal

evaluation = Evaluation.from_dataset(data_root)
sample, = evaluation.sample(1, seed=42, scope="paper")
original = CopyTradingOriginal(evaluation)
result = original.run_with_tool(model, sample, role="wallet")
```

The tool-only baseline fills the paper's 17 text fields and Coin candle image
from the current MEMEBench data. The only registered name is
`copytrading_original`; `bot="coin_bot"`, `"wallet_bot"`, or `"timing_bot"`
must match the assigned role. Bind it directly using
`original.for_sample(sample, role="wallet")` for a custom model loop. The
result has one row of paper fields, with `"Unavailable"` for missing values.
For Coin the separate `image_url` is a point-in-time PNG data URL or null;
multimodal adapters forward the URL as an image content part. The trusted
runner can call `original.get(sample)` to inspect all slots and coverage.

These are reconstructed input slots, not exact historic values. They use the
issued decision, restrict chain evidence to earlier timestamps and blocks,
and use only replies posted strictly before that timestamp. The issued first
BUY itself supplies Timing. No archived V9 file or outcome column is read for
these inputs. See [input coverage](input_coverage.md) for differences that
affect comparison with the paper, including comment threshold, uncertain
labels, closed-wallet cohorts, and the chart.

The wallet tool settles an observed SOL-pair round when a sale leaves at most 1% of that round's peak token quantity and the block order establishes the close. It books the full round cost and the observed sale proceeds at that point. A later buy starts a new round with its own cost and peak. Subsequent sales consume the active position first. Any excess sold from old dust contributes proceeds to the token's closed rounds at the observed sale price, with zero additional cost.

The token-level return divides the total USD sale proceeds of its closed rounds by their total USD buy costs, so 1.0 is break-even. Standard deviation and the zero-mean t-statistic use net returns. Realized profit for the same cohort is available in USD and SOL.

Each open round reports its quantity, buy cost, sale proceeds, unit price, market value, and return multiple in the applicable units. The SOL and USD multiples each divide sale proceeds plus remaining market value by buy cost in that currency. Costs and proceeds use each swap's recorded amounts. Both marks use the latest visible market swap with a valid SOL price for the token, ordered by timestamp, block, and swap ID for ties. Each USD amount uses the SOL leg's recorded USD value when available, then the token leg's USD value. Missing evidence makes the affected value null. Portfolio totals cover resolved open positions and require complete evidence for the reported metric. The tool excludes the target token, transfer flows, fees, and copier P&L. Coin launch/sniper signals count visible, rule-matching activity. Comments and chart interpretation remain model judgments.
