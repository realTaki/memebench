"""Timing agent for the historical MEMEBench copy-trading task.

The system instruction, user template and output schema come unchanged from
lyc0603/copytrading, scripts/prompt.py @ b1cb1bc39974f07fce0f44c343975715215508d3
(MIT license reproduced below). No chart, upstream few-shot examples or labels are injected.
"""
from ..._copy_trading_prompts import TIMING_SYSTEM as SYSTEM
from ..._copy_trading_prompts import TIMING_USER_TEMPLATE as USER_TEMPLATE
from ..._copy_trading_prompts import TIMING_OUTPUT_SCHEMA as OUTPUT_SCHEMA
from .._agent_contract import run_agent
from .._timing_display import timing_display

_GUIDANCE = ('The selected timing direction uses first-buy USD amount and token quantity; price is context only. '
 'If available, call timing_amount_quantity. The rule qualifies only if both values are above their frozen TRAIN Q25. '
 'Use the tool’s matched field for the unrounded comparison. '
 'A missing training profile means the rule is unscored. This sample is an observed first BUY.')


def run(model, sample, tools, *, features=None):
    """Call model(system=..., user=..., tools=...) and return its output unchanged.

    Default: original system instruction with an adapted point-in-time user observation.
    For the original user text, supply exactly the substitution fields in USER_TEMPLATE
    via features, already formatted as in upstream scripts/mas_batch.py. The caller owns
    their point-in-time provenance; no missing original inputs are guessed. Model adapters
    can use OUTPUT_SCHEMA for structured responses and handle tool routing themselves.
    """
    return run_agent(model, sample, tools, system=SYSTEM, template=USER_TEMPLATE,
                     schema=OUTPUT_SCHEMA, guidance=_GUIDANCE, features=features,
                     trade_display=timing_display)
