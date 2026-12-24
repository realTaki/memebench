"""Wallet agent for the historical MEMEBench copy-trading task.

The system instruction, user template and output schema come unchanged from
lyc0603/copytrading, scripts/prompt.py @ b1cb1bc39974f07fce0f44c343975715215508d3
(MIT license reproduced below). No chart, upstream few-shot examples or labels are injected.
"""
from .prompts import WALLET_SYSTEM as SYSTEM
from .prompts import WALLET_USER_TEMPLATE as USER_TEMPLATE
from .prompts import WALLET_OUTPUT_SCHEMA as OUTPUT_SCHEMA
from .prompts import run_agent

_GUIDANCE = (
    "Number of Trades counts each eligible mint once from its first closed round. "
    "Historical USD returns are proceeds-to-cost multiples with 1.0 at break-even. "
    "A sale leaving at most 1% of a round's peak quantity settles it. "
    "Recent return windows rank eligible tokens by first buy, newest first."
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
