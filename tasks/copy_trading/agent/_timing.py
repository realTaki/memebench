"""Timing agent for the historical MEMEBench copy-trading task.

The system instruction, user template and output schema come unchanged from
lyc0603/copytrading, scripts/prompt.py @ b1cb1bc39974f07fce0f44c343975715215508d3
(MIT license reproduced below). No chart, upstream few-shot examples or labels are injected.
"""
from .prompts import TIMING_SYSTEM as SYSTEM
from .prompts import TIMING_USER_TEMPLATE as USER_TEMPLATE
from .prompts import TIMING_OUTPUT_SCHEMA as OUTPUT_SCHEMA
from .prompts import run_agent
from decimal import Decimal


def _display(value, *, usd=False, price=False):
    if value is None:
        return None
    number = Decimal(str(value))
    if not number.is_finite():
        return None
    prefix = "$" if usd else ""
    if usd and not price and (number == 0 or Decimal(".01") <= number < 1000):
        cents = f"{number:.2f}"
        return prefix + ("1K" if cents == "1000.00" else cents)

    rounded = Decimal(f"{number:.4g}").normalize()
    exponent = rounded.adjusted()
    if not price and 3 <= exponent < 15:
        group = min(exponent // 3, 3)
        scaled = rounded.scaleb(-3 * group)
        return prefix + format(scaled, "f") + ("K", "M", "B")[group - 1]
    if exponent < -4 or exponent >= 4:
        return f"{prefix}{rounded.scaleb(-exponent):f}e{exponent}"
    return prefix + format(rounded, "f")


def timing_display(fields):
    # mas_batch.py uses .2e for unit price and rounds amount and quantity to
    # two decimals. We keep up to four significant digits for compact values
    # so tiny buys stay visible and large token counts fit in the observation.
    result = dict(fields)
    for name in ("unit_price_usd", "unit_price_usd_context", "amount_usd", "amount_usd_q25",
                 "token_quantity", "token_quantity_q25"):
        if name in fields:
            result[name] = _display(fields[name], usd="usd" in name, price=name.startswith("unit_price"))
    return result


_GUIDANCE = (
 'Use timing_amount_quantity for the first-buy USD amount, token quantity, and frozen TRAIN Q25 threshold status, '
 'and timing_entry_context for point-in-time entry coordinates (age since launch, entry vs prior ATH/latest price, '
 'sizing relative to the wallet\'s prior median trade, and share of the token\'s recent 5-minute flow). '
 'The selected paper timing rule qualifies only if both amount and quantity are above their frozen TRAIN Q25; '
 'use timing_amount_quantity\'s matched field for the unrounded comparison. '
 'A missing training profile means the threshold rule is unscored. This sample is an observed first BUY.'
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
                     schema=OUTPUT_SCHEMA, guidance=_GUIDANCE, features=features,
                     trade_display=timing_display)
