"""Compact model-facing values for the current timing task."""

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
