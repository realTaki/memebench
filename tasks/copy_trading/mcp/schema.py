"""Native MCP tool contract shared by the evaluator and data-free clients."""
from copy import deepcopy

from .chart_diagnostics import MAX_CHART_INTERVAL_SECONDS, MAX_CHART_SLOTS

CUTOFF_TIMESTAMP_PATTERN = (
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2})"
    r"(?:\.([0-9]{1,9}))?(Z|[+-][0-9]{2}:[0-9]{2})"
)

ASC_ORDER_TOOLS = frozenset((
    'token_history', 'wallet_history', 'token_ohlcv', 'token_transfers', 'token_replies',
))
DESC_ORDER_TOOLS = frozenset((
    'wallet_closed_projects', 'wallet_open_positions',
))
ORDERABLE_TOOLS = ASC_ORDER_TOOLS | DESC_ORDER_TOOLS


def tool_schema(name, description, **properties):
    """Provider-neutral signature for one endpoint, with no identity/cutoff args."""
    schema = {
        "type": "object", "additionalProperties": False,
        "properties": {
            "limit": {"type": "integer", "minimum": 1, "maximum": 1000, "default": 100,
                      "description": "Rows per page. Larger pages use more input tokens."},
            "offset": {"type": "integer", "minimum": 0, "default": 0,
                       "description": "Zero-based row offset. next_offset follows the full page in the same order. If display clips rows, summarize before printing or retry this offset with a smaller limit."},
            **deepcopy(properties),
        },
    }
    if name == "token_candlestick_chart":
        schema["dependentRequired"] = {
            "interval_seconds": ["window_minutes"],
            "window_end": ["window_minutes"],
        }
    description += " Returns rows, total count and next_offset (null at end)."
    return {"name": name, "description": description, "input_schema": schema}


_TOOL_DESCRIPTIONS = {
    "token_metadata": "Read verified launch identity (name and symbol), launch/graduation status and any available pre-decision snapshot fields. Missing fields are not evidence of absence.",
    "token_market_summary": "Read a point-in-time market snapshot: price/ATH/drawdown, recent 1m/5m/15m flow, creator activity, and buyer concentration.",
    "token_history": "Read pre-decision token swaps: time, block, trader, input/output tokens, amounts and USD values. History can span many pages.",
    "wallet_history": "Read pre-decision wallet swaps: time, block, input/output tokens, amounts and USD values. History can span many pages.",
    "timing_amount_quantity": "Read the observed first-buy amounts and TRAIN threshold status.",
    "timing_entry_context": "Read point-in-time entry coordinates: age since launch, entry vs prior ATH/latest price, sizing vs wallet median, and recent flow.",
    "token_replies": "Read pre-decision reply IDs, timestamps and author addresses. A total count of zero means no visible replies.",
    "token_transfers": "Read pre-decision transfers: block, time, sender, recipient and reported token amount.",
    "token_launches": "Read launch facts and graduation status at the decision.",
    "wallet_rolling_returns": "Read realized wallet returns, win rate, return distribution, sizing/hold stats, and open-position totals.",
    "wallet_closed_projects": "Read per-token realized closed-project history with ROI, cost, and hold duration (newest first by default).",
    "wallet_open_positions": "Read per-token open positions with point-in-time SOL/USD marks (newest first by default).",
    "token_early_buy_signals": "Read early non-creator buy signals: block ranges, buys, buyers and whether each range is covered. A null match is inconclusive.",
    "token_ohlcv": "Read point-in-time candle bars with explicit quote units (supports order='asc' or 'desc').",
    "token_gradual_bundle_evidence": "Link transfers and staggered buys; returns status, counts, block ranges and example links. May scan both trade and transfer history.",
    "token_bump_evidence": "Read transfer-linked bump trading evidence, match and reason. May scan both trade and transfer history.",
    "token_comment_bot": "Read visible, annotated, Bot-labelled and unknown reply counts. Three Bot labels qualify; a null match is inconclusive.",
    "token_candlestick_chart": "Render a point-in-time candlestick and SOL-volume PNG with time bounds and bar metadata. Includes image processing in addition to aggregation.",
}

_CHART_ARGS = {
    "window_minutes": {"type": "integer", "minimum": 1, "maximum": 2**63 - 1,
                       "description": f"Fixed lookback in minutes (at most {MAX_CHART_SLOTS} bars at the selected interval). Omit all window fields for the adaptive overview."},
    "interval_seconds": {"type": "integer", "minimum": 1, "maximum": MAX_CHART_INTERVAL_SECONDS,
                         "description": "Bar width for a fixed window; requires window_minutes. If omitted for a fixed window, bars are 60 seconds wide."},
    "window_end": {"type": "string", "format": "date-time", "pattern": f"^{CUTOFF_TIMESTAMP_PATTERN}$",
                   "description": "End of a fixed window, with an explicit timezone, no later than the decision time. Requires window_minutes. Defaults to the decision time."},
}

_ORDER_ASC_ARG = {
    "order": {"type": "string", "enum": ["asc", "desc"], "default": "asc",
              "description": "Sort direction: 'asc' (oldest first, default) or 'desc' (newest first)."},
}

_ORDER_DESC_ARG = {
    "order": {"type": "string", "enum": ["asc", "desc"], "default": "desc",
              "description": "Sort direction: 'desc' (newest first, default) or 'asc' (oldest first)."},
}


def _extra_schema_args(name):
    if name == "token_candlestick_chart":
        return _CHART_ARGS
    if name in ASC_ORDER_TOOLS:
        return _ORDER_ASC_ARG
    if name in DESC_ORDER_TOOLS:
        return _ORDER_DESC_ARG
    return {}


def tool_specs(names):
    """Fresh, provider-neutral specifications for an operator-selected menu."""
    return tuple(tool_schema(name, _TOOL_DESCRIPTIONS[name], **_extra_schema_args(name))
                 for name in names)
