# CopyTrading original paper task

This entry point presents the three paper roles' original field names and
formatting, using current canonical MEMEBench evidence. The
[modern task](../copy_trading/README.md) is a separate entry point with its own
tool registry. Both score against the same trusted task table. Its default `scope="paper"`
selects the MEMEBench paper-token cohort, not exact original-paper row membership
or labels. See the [author-row precomputation gate](../../docs/author-paper-samples.md)
before reporting paper-aligned evaluation.

```python
from tasks.copy_trading_original import CopyTradingOriginal

task = CopyTradingOriginal.from_dataset(".")
sample, = task.sample(1, seed=42)  # the default scope is "paper"

def model(*, system, user, tools):
    # Expose tools.tool_schemas only. Forward a returned PNG data URL as an
    # image part (Coin only); never send the dataset or evaluator to the model.
    assert tools.names == ("copytrading_original",)
    return {"result": False}

responses = task.run_roles({role: model for role in ("coin", "wallet", "timing")}, sample)
# Or run just one role:
result = task.run_with_tool(model, sample, role="wallet")
```

Each role gets exactly one registered tool, `copytrading_original` with
`bot` restricted to `coin_bot`, `wallet_bot`, or `timing_bot` for its assigned
role. The callable returns one row in `rows`, plus `count` and `next_offset`.
The Coin response has a separate `image_url` (PNG data URL or null).
`"Unavailable"` means the field cannot be resolved at the cutoff.
Use `task.for_sample(sample, role=...)` to bind the tool manually, or
`task.get(sample)` for a trusted coverage inspection. Call
`task.evaluation.verify(sample["sample_id"], prediction)` only after each
role has answered and the runner has applied a preselected fusion rule.
`run_roles` runs the three roles independently; it does not select weights.

The 17 text fields and K-line image are **reconstructed**, not claims of
identical historic values. Chain evidence precedes both the sample timestamp
and block; replies precede the timestamp. The first buy itself supplies the
Timing fields. The [field-by-field coverage ledger](#paper-inputs-and-differences) explains
which paper definitions carry over, which current inputs differ, and the paper's
two-positive Comment Bot rule. Old A/B and V9 inputs never enter this path.

## Paper inputs and differences

- **Wallet (9 text fields):** return mean, volatility and t-statistic, closed-token count, three recent return windows, and seconds since the first and latest eligible project buy. Only returns closed before the decision enter these USD statistics.
- **Coin (5 text fields and one image):** launch, sniper, bump and comment-bot flags, prior comment history, and a newly rendered candlestick chart. Original requires two known bot replies, versus three in the modern task. Missing labels can leave the flag unknown; current comment text is not a verified historical revision.
- **Timing (3 text fields):** price, USD amount and token quantity from the first buy. The author's source can select a first swap that is a sale. Missing inputs stay unavailable, not zero or negative.

These match the authors' input slots, not necessarily their historical feature values. Launch, wallet and candle evidence are restricted to what is visible at the decision. The complete field mappings are next to their implementations in [`task.py`](task.py).

## Run the optional three-role application

The task-level `run_coin_agent.py`, `run_wallet_agent.py` and `run_timing_agent.py` each launch one role.
See [agent/](agent/README.md) for the bounded original-tool runner with
ChatGPT OAuth and explicit API Key modes.

## Prior agent code and reproducibility

This task owns its prompts and evaluator. Its application
defaults to the authors’ two few-shot demonstrations per role, following the
[pinned batch recipe](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/scripts/mas_batch.py#L39-L118).
The [agent documentation](agent/README.md#published-few-shot-demonstrations)
specifies the exact assets and replay. The standalone
`CopyTradingOriginal` library still supplies role instructions and bound
evidence to the caller's own adapter; it does not mandate demo or transport
policy.

The earlier experiment's [pipeline and execution entry points](https://github.com/realTaki/web3data_collecting/blob/b82d81d4df296bac943ad902af64f272947bdc4b/memebench/README.md)
compiled `memebench.pipeline --through compile` and used
`mas/reviewed_run.py` for actual execution. Its `prompt_combinations.py`
built MiniMax C1 continuous-score requests with synthetic examples and fitted
thresholds; `prompt_pilot_eval.py` fitted fusion weights on validation.
That A/B experiment, its provider infrastructure, source processing and
historical artifacts stay in the separate repository. They are not a portable
paper-only agent and have no runtime dependency here. This task consolidates
the reusable role and prompt code, not historic outcomes, runtime secrets,
or a claim to reproduce the historic results.
