"""Coin agent for the historical MEMEBench copy-trading task.

The system instruction, user template and output schema come unchanged from
lyc0603/copytrading, scripts/prompt.py @ b1cb1bc39974f07fce0f44c343975715215508d3
(MIT license reproduced below). No chart, upstream few-shot examples or labels are injected.
"""
from .prompts import COIN_SYSTEM as SYSTEM
from .prompts import COIN_USER_TEMPLATE as USER_TEMPLATE
from .prompts import COIN_OUTPUT_SCHEMA as OUTPUT_SCHEMA
from .prompts import run_agent

_GUIDANCE = (
    "Transfer links and staggered buys are leads, not proof of common ownership or wash trading. "
    "Bot-comment counts are lower bounds when some replies have unknown status."
)


def run(model, sample, tools, *, features=None):
    """Call model(system=..., user=..., tools=...) and return its output unchanged.

    Default: original system instruction with an adapted point-in-time user observation.
    For the original user text, supply exactly the substitution fields in USER_TEMPLATE
    via features, already formatted as in upstream scripts/mas_batch.py. The caller owns
    their point-in-time provenance; no missing original inputs are guessed. Model adapters
    can use OUTPUT_SCHEMA for structured responses and handle tool routing themselves.
    """
    return run_agent(model, sample, tools, system=SYSTEM, template=USER_TEMPLATE,
                     schema=OUTPUT_SCHEMA, guidance=_GUIDANCE, features=features)
