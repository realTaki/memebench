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
Timing fields. The [field-by-field coverage ledger](input_coverage.md) explains
which paper definitions carry over, which current inputs differ, and the paper's
two-positive Comment Bot rule. Old A/B and V9 inputs never enter this path.

## Run the optional three-role application

The task-level `run_coin_agent.py`, `run_wallet_agent.py` and `run_timing_agent.py` each launch one role.
See [agent/](agent/README.md) for the bounded original-tool runner with
ChatGPT OAuth and explicit API Key modes.

## Prior agent code and reproducibility

The role prompts are shared with the modern task. Historical demonstrations
are recorded in the pinned [upstream examples](https://github.com/lyc0603/meme/blob/3c899a1fdc991d92986b6fb8cfd6039e4d2ca810/scripts_cs/prompt.py).
Neither task loads them or fetches their chart URLs. Those examples are not the
synthetic C1 examples, and must not be used in a blind run without checking
for overlap with the held-out cases.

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
