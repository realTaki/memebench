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
    'Start with token_metadata (immutable name, symbol, description, socials, pool, and point-in-time graduation) '
    'and token_market_summary (price/ATH/drawdown, 1m/5m/15m volume and order flow, creator sell activity, and buyer concentration). '
    'Use token_history, token_launches, token_transfers and token_replies for detailed records (pass order="desc" for most recent rows first). '
    'Read comment history from structured reply rows. Use the full user_address to compare authors. '
    'Use token_early_buy_signals for observed bundle and sniper rule hits and token_ohlcv for observed chart bars. '
    'Use token_candlestick_chart for an adaptive full-history PNG with price candles and SOL volume bars. For a fixed view specify window_minutes and interval_seconds. '
    'Use token_gradual_bundle_evidence to inspect target-token transfers and staggered buys. '
    'These are leads, not a gradual-bundle label, proof of shared wallet ownership, or evidence of SOL funding. '
    'Use token_bump_evidence for the transfer-linked group rule (score > 50). Transfers can link paid collaborators. '
    'Use token_comment_bot for strictly prior bot-comment counts. matched is true at 3 positives; with unknown replies the count is a lower bound and the threshold can be null. '
    'A bump signal describes a repeated trading pattern, not proof of wash trading; unknown is not negative. '
    'Use reply text and chart shape as contextual evidence, with uncertainty for missing records.'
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
