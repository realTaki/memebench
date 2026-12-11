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
 'Use wallet_rolling_returns for realized performance, win rate, return distribution (median/p25/p75/min/max), '
 'profit factor, sizing/hold stats, and open-position totals. '
 'Use wallet_closed_projects for per-token realized history and wallet_open_positions for paginated open-position details (newest first by default). '
 'Use wallet_history for raw swaps (pass order="desc" for most recent swaps first). '
 'For Number of Trades, use closed_token_count. Count each eligible mint once, starting at its first closed round. '
 'Read mean, median, and latest returns as proceeds-to-cost multiples, with 1.0 at break-even. '
 'Recent return windows rank eligible tokens by their first buy, newest first. '
 'Use seconds_since_latest_project_buy for the time since that newest project started. '
 'A sale leaving at most 1% of the round\'s peak quantity settles it. '
 'Use the USD closed-round statistics for historical project returns. For open positions, '
 'open_rounds reports portfolio totals in SOL and USD and wallet_open_positions lists individual positions.'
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
