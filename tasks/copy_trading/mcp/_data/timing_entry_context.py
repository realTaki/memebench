"""Point-in-time entry timing coordinates relative to launch, price, wallet sizing, and flow."""

from __future__ import annotations

from math import fsum, isfinite

import pyarrow as pa
import pyarrow.compute as pc

from ._history import _NS_PER_TICK, _cutoff_ticks
from ._history_layout import BLOCK, IDENTITY, INPUT, OUTPUT, TIME
from .token_history import token_history
from .token_launches import token_launches
from .wallet_rolling_returns import wallet_settlement

_SOL = "So11111111111111111111111111111111111111112"
# Match token_market_summary and OHLCV on equal-time/block USD price endpoints.
_ORDER = [TIME, BLOCK, "tx_id", "log_index", IDENTITY]
_COLUMNS = [
    *_ORDER, INPUT, OUTPUT,
    "input_amount", "output_amount", "input_amount_usd", "output_amount_usd",
]

_SCHEMA = pa.schema([
    ("seconds_since_launch", pa.float64()),
    ("blocks_since_launch", pa.int64()),
    ("graduated_before_entry", pa.bool_()),
    ("entry_amount_usd", pa.float64()),
    ("entry_unit_price_usd", pa.float64()),
    ("prior_first_price_usd", pa.float64()),
    ("prior_latest_price_usd", pa.float64()),
    ("prior_ath_price_usd", pa.float64()),
    ("prior_atl_price_usd", pa.float64()),
    ("entry_vs_ath_ratio", pa.float64()),
    ("entry_vs_latest_price_ratio", pa.float64()),
    ("entry_vs_first_price_multiple", pa.float64()),
    ("wallet_prior_closed_count", pa.int64()),
    ("wallet_median_buy_cost_usd", pa.float64()),
    ("wallet_mean_buy_cost_usd", pa.float64()),
    ("entry_size_vs_wallet_median_ratio", pa.float64()),
    ("entry_size_vs_wallet_mean_ratio", pa.float64()),
    ("token_prior_swap_count", pa.int64()),
    ("token_prior_1m_swap_count", pa.int64()),
    ("token_prior_5m_swap_count", pa.int64()),
    ("token_prior_5m_volume_usd", pa.float64()),
    ("entry_share_of_prior_5m_volume", pa.float64()),
    ("token_prior_5m_buy_volume_share", pa.float64()),
    ("seconds_since_last_token_swap", pa.float64()),
])


def _pos(value) -> bool:
    return type(value) in (int, float) and isfinite(value) and value > 0


def _ratio(num, den):
    if not (_pos(num) and _pos(den)):
        return None
    val = num / den
    return val if isfinite(val) else None


def timing_entry_context(root, reader, token_address, wallet_address, first_trade, before, *,
                         before_block=None, swaps=None, launches=None, wallet_summary=None):
    """Contextualize the observed first buy strictly against pre-decision evidence."""
    if launches is None:
        launches = token_launches(root, token_address, before, before_block=before_block)
    launch = launches.to_pylist()[0] if len(launches) == 1 else {}
    launch_block = launch.get("launch_block_id")
    launch_ts = launch.get("launch_timestamp")
    graduated = launch.get("graduated")

    before_us = _cutoff_ticks(before, "us")
    seconds_since_launch = (
        (before_us - _cutoff_ticks(launch_ts, "us")) / 1_000_000.0
        if launch_ts is not None else None
    )
    blocks_since_launch = (
        int(before_block - launch_block)
        if before_block is not None and launch_block is not None else None
    )

    entry_amount_usd = float(first_trade["amount_usd"]) if _pos(first_trade.get("amount_usd")) else None
    entry_unit_price_usd = float(first_trade["unit_price_usd"]) if _pos(first_trade.get("unit_price_usd")) else None

    if swaps is None:
        swaps = token_history(reader, token_address, before, before_block=before_block, columns=_COLUMNS)
    present_order = [c for c in _ORDER if c in swaps.column_names]
    present_cols = [c for c in _COLUMNS if c in swaps.column_names]
    rows = swaps.select(present_cols)
    if launch_ts is not None and len(rows):
        launched_scalar = pa.scalar(launch_ts, type=rows.schema.field(TIME).type)
        since_launch = pc.greater_equal(rows[TIME], launched_scalar)
        if launch_block is not None:
            not_prelaunch = pc.fill_null(pc.greater_equal(rows[BLOCK], launch_block), True)
            rows = rows.filter(pc.and_(since_launch, not_prelaunch))
        else:
            rows = rows.filter(since_launch)
    if len(rows) and present_order:
        rows = rows.sort_by([(c, "ascending") for c in present_order])

    time_unit = rows.schema.field(TIME).type.unit
    ns_per_tick = _NS_PER_TICK[time_unit]
    if len(rows):
        time_col_idx = rows.schema.get_field_index(TIME)
        rows = rows.set_column(time_col_idx, TIME, pc.cast(rows[TIME], pa.int64()))

    first_usd = latest_usd = ath_usd = atl_usd = None
    total_swaps = swaps_1m = swaps_5m = 0
    buy_usd_5m, sell_usd_5m = [], []
    last_swap_us = None
    cutoff_1m = before_us - 60_000_000
    cutoff_5m = before_us - 300_000_000

    for batch in rows.to_batches(max_chunksize=10_000):
        for row in batch.to_pylist():
            src, dst = row[INPUT], row[OUTPUT]
            is_buy = dst == token_address and src != token_address
            is_sell = src == token_address and dst != token_address
            if not (is_buy or is_sell):
                continue
            target_leg, quote_leg = ("output", "input") if is_buy else ("input", "output")
            base_amt = row[f"{target_leg}_amount"]
            usd_amt = row[f"{quote_leg}_amount_usd"]
            if not _pos(usd_amt):
                usd_amt = row[f"{target_leg}_amount_usd"]

            total_swaps += 1
            ts_raw = row[TIME]
            ts_us = (ts_raw * ns_per_tick // 1000) if ts_raw is not None else None
            if ts_us is not None:
                if last_swap_us is None or ts_us > last_swap_us:
                    last_swap_us = ts_us
                if ts_us >= cutoff_1m:
                    swaps_1m += 1
                if ts_us >= cutoff_5m:
                    swaps_5m += 1
                    if _pos(usd_amt):
                        (buy_usd_5m if is_buy else sell_usd_5m).append(usd_amt)

            if _pos(usd_amt) and _pos(base_amt):
                p_usd = usd_amt / base_amt
                if _pos(p_usd):
                    if first_usd is None:
                        first_usd = p_usd
                    latest_usd = p_usd
                    ath_usd = p_usd if ath_usd is None else max(ath_usd, p_usd)
                    atl_usd = p_usd if atl_usd is None else min(atl_usd, p_usd)

    b5 = fsum(buy_usd_5m)
    s5 = fsum(sell_usd_5m)
    v5 = b5 + s5

    if wallet_summary is None:
        wallet_summary = wallet_settlement(
            reader, root, wallet_address, before, before_block=before_block,
            exclude_token=token_address, mark_open_positions=False,
        )["summary"]
    w_closed = wallet_summary.get("closed_token_count")
    w_med_cost = wallet_summary.get("median_buy_cost_usd")
    w_mean_cost = wallet_summary.get("mean_buy_cost_usd")

    out = {
        "seconds_since_launch": seconds_since_launch,
        "blocks_since_launch": blocks_since_launch,
        "graduated_before_entry": graduated,
        "entry_amount_usd": entry_amount_usd,
        "entry_unit_price_usd": entry_unit_price_usd,
        "prior_first_price_usd": first_usd,
        "prior_latest_price_usd": latest_usd,
        "prior_ath_price_usd": ath_usd,
        "prior_atl_price_usd": atl_usd,
        "entry_vs_ath_ratio": _ratio(entry_unit_price_usd, ath_usd),
        "entry_vs_latest_price_ratio": _ratio(entry_unit_price_usd, latest_usd),
        "entry_vs_first_price_multiple": _ratio(entry_unit_price_usd, first_usd),
        "wallet_prior_closed_count": w_closed,
        "wallet_median_buy_cost_usd": w_med_cost,
        "wallet_mean_buy_cost_usd": w_mean_cost,
        "entry_size_vs_wallet_median_ratio": _ratio(entry_amount_usd, w_med_cost),
        "entry_size_vs_wallet_mean_ratio": _ratio(entry_amount_usd, w_mean_cost),
        "token_prior_swap_count": total_swaps,
        "token_prior_1m_swap_count": swaps_1m,
        "token_prior_5m_swap_count": swaps_5m,
        "token_prior_5m_volume_usd": v5,
        "entry_share_of_prior_5m_volume": _ratio(entry_amount_usd, v5),
        "token_prior_5m_buy_volume_share": (b5 / v5) if v5 > 0 else None,
        "seconds_since_last_token_swap": ((before_us - last_swap_us) / 1_000_000.0) if last_swap_us is not None else None,
    }
    return pa.Table.from_pylist([out], schema=_SCHEMA)
