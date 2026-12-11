"""Observed-trade open, high, low, close and volume per UTC interval.

This follows the archived MEMEBench observed-trade candle protocol, not
the old copytrading plot inputs: those used SOL-side swaps and SOL-leg
USD prices. Native and USD output here are separate series and must
never be added together.
"""

# Unlike authors meme/data_loader.py:129–185, open from the first observed trade
# rather than the last bin close; preserve gaps and do not invent an opening price.

import math

import pyarrow as pa
import pyarrow.compute as pc

from ._history import _NS_PER_TICK, _cutoff_ticks
from ._history_layout import BLOCK, IDENTITY, INPUT, OUTPUT, TIME
from .token_history import token_history
from .token_launches import token_launches

_TS = pa.timestamp("s", tz="UTC")
_SCHEMA = pa.schema([
    ("token_address", pa.string()),
    ("bucket_start", _TS),
    ("bucket_end", _TS),
    ("price_basis", pa.string()),
    ("quote_token_address", pa.string()),
    ("open", pa.float64()),
    ("high", pa.float64()),
    ("low", pa.float64()),
    ("close", pa.float64()),
    ("volume_base", pa.float64()),
    ("volume_quote", pa.float64()),
    ("trade_count", pa.int64()),
    ("buy_count", pa.int64()),
    ("sell_count", pa.int64()),
])
_ORDER = [TIME, BLOCK, "tx_id", "log_index", IDENTITY]
_COLUMNS = [*_ORDER, INPUT, OUTPUT, "input_amount", "output_amount",
            "input_amount_usd", "output_amount_usd"]


def _positive(value):
    return value is not None and math.isfinite(value) and value > 0


def token_ohlcv(root, reader, token_address, before, *, before_block=None, interval_seconds=60,
                bucket_origin=None, swaps=None, launches=None):
    """Aggregate only observed swaps at/after launch and before both cutoffs.

    UTC bins are [start, end), anchored to bucket_origin (default: Unix epoch). Native price
    is opposite-mint amount per target-token unit; native quote volume is
    that opposite mint's amount. USD uses the recorded target-leg USD
    value divided by target-token amount, with that same USD value as
    quote volume. Base volume always uses target-token units. A swap
    appears once per eligible series; do not add series or quote mints.

    No empty bins or forward fill. The last observed bar may be partial,
    especially with a block cutoff (bucket_end is not a completeness claim).
    Open and close use a stable event order, not within-block chain
    execution order. Without a unique known launch, return no bars.
    """
    if type(interval_seconds) is not int or interval_seconds <= 0:
        raise ValueError("interval_seconds must be a positive integer")
    # Chart windows can start between UTC minute boundaries. Align the actual
    # swaps to that origin so earlier trades never enter the first window bar.
    origin_us = _cutoff_ticks(bucket_origin, "us") if bucket_origin is not None else 0
    schema = _SCHEMA
    if bucket_origin is not None:
        for name in ("bucket_start", "bucket_end"):
            schema = schema.set(schema.get_field_index(name), pa.field(name, pa.timestamp("us", tz="UTC")))
    if launches is None:
        launches = token_launches(root, token_address, before, before_block=before_block)
    if len(launches) != 1:
        return pa.Table.from_pylist([], schema=schema)
    launched = launches["launch_timestamp"][0]
    launch_block = launches["launch_block_id"][0].as_py()
    if not launched.is_valid or launch_block is None:
        return pa.Table.from_pylist([], schema=schema)

    if swaps is not None:
        rows = swaps.select(_COLUMNS)
    else:
        rows = token_history(reader, token_address, before, before_block=before_block, columns=_COLUMNS)
    time_type = rows.schema.field(TIME).type
    since_launch = pc.greater_equal(rows[TIME], launched)
    not_prelaunch_block = pc.fill_null(pc.greater_equal(rows[BLOCK], launch_block), True)
    rows = rows.filter(pc.and_(since_launch, not_prelaunch_block))
    if pc.any(pc.or_kleene(pc.is_null(rows[IDENTITY]), pc.equal(rows[IDENTITY], ""))).as_py():
        raise ValueError("swap ID is missing; cannot honor deterministic candle order")
    rows = rows.sort_by([(column, "ascending") for column in _ORDER])
    # Integer conversion preserves assigned buckets for timestamps below second resolution.
    ns_per_tick = _NS_PER_TICK[time_type.unit]
    interval_us = interval_seconds * 1_000_000
    output_unit_us = 1 if bucket_origin is not None else 1_000_000
    rows = rows.set_column(0, TIME, pc.cast(rows[TIME], pa.int64()))
    stats = {}
    for batch in rows.to_batches(max_chunksize=10_000):
        for row in batch.to_pylist():
            is_buy = row[OUTPUT] == token_address and row[INPUT] != token_address
            is_sell = row[INPUT] == token_address and row[OUTPUT] != token_address
            if not (is_buy or is_sell):
                continue  # A same-mint swap has no price.
            target, quote_leg = ("output", "input") if is_buy else ("input", "output")
            base = row[f"{target}_amount"]
            if not _positive(base):
                continue
            time_us = row[TIME] * ns_per_tick // 1000
            bucket = (time_us - (time_us - origin_us) % interval_us) // output_unit_us
            for basis, quote_mint, quote in (
                ("native", row[f"{quote_leg}_token_address"], row[f"{quote_leg}_amount"]),
                ("usd", "USD", row[f"{target}_amount_usd"]),
            ):
                if not quote_mint or not _positive(quote):
                    continue
                price = quote / base
                if not _positive(price):
                    continue
                key = (bucket, basis, quote_mint)
                if key not in stats:
                    # Table 1 calls for a candle chart at entry. The author's
                    # reference/meme/environ/data_loader.py:129-139 replaces
                    # each later open with the previous close and expands the
                    # high/low accordingly. We keep actual trades for all four
                    # prices so a gap between observed intervals stays visible.
                    stats[key] = {
                        "token_address": token_address, "bucket_start": bucket,
                        "bucket_end": bucket + interval_us // output_unit_us, "price_basis": basis,
                        "quote_token_address": quote_mint, "open": price, "high": price,
                        "low": price, "close": price, "volume_base": 0.,
                        "volume_quote": 0., "trade_count": 0, "buy_count": 0, "sell_count": 0,
                    }
                bar = stats[key]
                bar["close"] = price
                bar["high"] = max(bar["high"], price)
                bar["low"] = min(bar["low"], price)
                bar["volume_base"] += base
                bar["volume_quote"] += quote
                bar["trade_count"] += 1
                bar["buy_count" if is_buy else "sell_count"] += 1
    for bar in stats.values():
        if not math.isfinite(bar["volume_base"]) or not math.isfinite(bar["volume_quote"]):
            raise ValueError("observed volume overflow")
    return pa.Table.from_pylist([stats[key] for key in sorted(stats)], schema=schema)
