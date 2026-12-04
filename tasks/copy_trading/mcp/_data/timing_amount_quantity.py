

# Paper Table 1 / §5.1.3 illustrates the TRAIN Q25. Modern requires both amount
# and quantity strictly above frozen TRAIN Q25; price is context and no profile = unscored.# Paper: Table 1 and §5.1.3 use training-percentile purchase conditions.
# Upstream: scripts/ml_features.py:197-211 takes first swap (buy or sell);
# scripts/prompt.py:438-449 shows all three fields below fixed numbers.
# MEMEBench: observed first BUY; retain only USD amount and quantity > frozen
# TRAIN Q25. Unit price remains context; it is not a gate.

"""Selected first-buy timing signal from a trusted TRAIN-only fit."""

from collections.abc import Mapping
from math import isfinite


def _number(value, *, allow_zero=False):
    if type(value) not in (int, float) or not isfinite(value):
        return None
    return float(value) if value > 0 or (allow_zero and value == 0) else None


def validate_train_profile(profile):
    """Validate a frozen caller-supplied threshold configuration, not its provenance."""
    if profile is None:
        return None
    required = {"amount_usd_q25", "token_quantity_q25", "training_revision"}
    if not isinstance(profile, Mapping) or set(profile) != required:
        raise ValueError("provide amount_usd_q25, token_quantity_q25 and training_revision")
    a = _number(profile["amount_usd_q25"], allow_zero=True)
    q = _number(profile["token_quantity_q25"], allow_zero=True)
    rev = profile["training_revision"]
    if a is None or q is None or not isinstance(rev, str) or not rev.strip():
        raise ValueError("invalid TRAIN-only Q25 profile")
    return {"amount_usd_q25": a, "token_quantity_q25": q, "training_revision": rev.strip()}


def timing_amount_quantity(first_trade, *, train_profile=None):
    """Amount USD and token quantity must each be strictly above their TRAIN Q25."""
    profile = validate_train_profile(train_profile)
    amount = _number(first_trade.get("amount_usd"))
    quantity = _number(first_trade.get("token_quantity"))
    if amount is None or quantity is None:
        matched, status = None, "missing_first_buy_inputs"
    elif profile is None:
        matched, status = None, "train_thresholds_required"
    else:
        matched = amount > profile["amount_usd_q25"] and quantity > profile["token_quantity_q25"]
        status = "evaluated"
    return {"definition": "amount_quantity_only", "amount_usd": amount,
            "token_quantity": quantity,
            "unit_price_usd_context": _number(first_trade.get("unit_price_usd")),
            "amount_usd_q25": None if profile is None else profile["amount_usd_q25"],
            "token_quantity_q25": None if profile is None else profile["token_quantity_q25"],
            "training_revision": None if profile is None else profile["training_revision"],
            "matched": matched, "status": status}
