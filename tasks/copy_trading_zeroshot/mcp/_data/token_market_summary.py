"""Point-in-time market, order-flow, creator activity, and concentration snapshot."""

from __future__ import annotations

from collections import defaultdict
from math import fsum, isfinite

import pyarrow as pa
import pyarrow.compute as pc

from ._history import _NS_PER_TICK, _cutoff_ticks
from ._history_layout import BLOCK, IDENTITY, INPUT, OUTPUT, TIME, TRADER
from .token_history import token_history
from .token_launches import token_launches

_SOL = "So11111111111111111111111111111111111111112"
_ORDER = [TIME, BLOCK, "tx_id", "log_index", IDENTITY]
_COLUMNS = [
    *_ORDER, TRADER, INPUT, OUTPUT,
    "input_amount", "output_amount", "input_amount_usd", "output_amount_usd",
]

_SCHEMA = pa.schema([
    ("token_address", pa.string()),
    ("launch_block_id", pa.int64()),
    ("launch_timestamp", pa.timestamp("us", tz="UTC")),
    ("seconds_since_launch", pa.float64()),
    ("blocks_since_launch", pa.int64()),
    ("graduated", pa.bool_()),
    ("total_swap_count", pa.int64()),
    ("buy_count", pa.int64()),
    ("sell_count", pa.int64()),
    ("unique_traders", pa.int64()),
    ("unique_buyers", pa.int64()),
    ("unique_sellers", pa.int64()),
    ("first_price_sol", pa.float64()),
    ("latest_price_sol", pa.float64()),
    ("ath_price_sol", pa.float64()),
    ("atl_price_sol", pa.float64()),
    ("drawdown_from_ath_pct", pa.float64()),
    ("return_from_first_price_multiple", pa.float64()),
    ("first_price_usd", pa.float64()),
    ("latest_price_usd", pa.float64()),
    ("ath_price_usd", pa.float64()),
    ("atl_price_usd", pa.float64()),
    ("total_volume_sol", pa.float64()),
    ("buy_volume_sol", pa.float64()),
    ("sell_volume_sol", pa.float64()),
    ("net_buy_volume_sol", pa.float64()),
    ("buy_sell_volume_ratio", pa.float64()),
    ("total_volume_usd", pa.float64()),
    ("buy_volume_usd", pa.float64()),
    ("sell_volume_usd", pa.float64()),
    ("swaps_1m", pa.int64()),
    ("swaps_5m", pa.int64()),
    ("swaps_15m", pa.int64()),
    ("volume_sol_1m", pa.float64()),
    ("volume_sol_5m", pa.float64()),
    ("volume_sol_15m", pa.float64()),
    ("buy_volume_share_1m", pa.float64()),
    ("buy_volume_share_5m", pa.float64()),
    ("buy_volume_share_15m", pa.float64()),
    ("seconds_since_last_swap", pa.float64()),
    ("creator_buy_count", pa.int64()),
    ("creator_sell_count", pa.int64()),
    ("creator_bought_tokens", pa.float64()),
    ("creator_sold_tokens", pa.float64()),
    ("creator_sold_share_of_bought", pa.float64()),
    ("creator_net_sol", pa.float64()),
    ("creator_active_last_5m", pa.bool_()),
    ("top1_buyer_volume_share", pa.float64()),
    ("top5_buyer_volume_share", pa.float64()),
    ("top10_buyer_volume_share", pa.float64()),
])


def _pos(value) -> bool:
    return value is not None and isfinite(value) and value > 0


def token_market_summary(root, reader, token_address, before, *, before_block=None,
                         swaps=None, launches=None):
    """Return a compact point-in-time market snapshot strictly before the cutoff."""
    if launches is None:
        launches = token_launches(root, token_address, before, before_block=before_block)
    launch = launches.to_pylist()[0] if len(launches) == 1 else {}
    launch_block = launch.get("launch_block_id")
    launch_ts = launch.get("launch_timestamp")
    creator = launch.get("creator_address")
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

    if swaps is None:
        swaps = token_history(reader, token_address, before, before_block=before_block)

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

    total_swaps = buy_count = sell_count = 0
    traders, buyers, sellers = set(), set(), set()

    first_sol = latest_sol = ath_sol = atl_sol = None
    first_usd = latest_usd = ath_usd = atl_usd = None

    buy_sol_vals, sell_sol_vals = [], []
    buy_usd_vals, sell_usd_vals = [], []

    win_swaps = [0, 0, 0]       # 1m, 5m, 15m
    win_buy_sol = [[], [], []]
    win_sell_sol = [[], [], []]
    win_cutoffs = (before_us - 60_000_000, before_us - 300_000_000, before_us - 900_000_000)

    last_swap_us = None

    creator_buys = creator_sells = 0
    creator_bought_toks, creator_sold_toks = [], []
    creator_sol_in, creator_sol_out = [], []
    creator_active_5m = False

    non_creator_buyer_sol = defaultdict(float)

    for batch in rows.to_batches(max_chunksize=10_000):
        for row in batch.to_pylist():
            src, dst = row[INPUT], row[OUTPUT]
            is_buy = dst == token_address and src != token_address
            is_sell = src == token_address and dst != token_address
            if not (is_buy or is_sell):
                continue
            target_leg, quote_leg = ("output", "input") if is_buy else ("input", "output")
            base_amt = row[f"{target_leg}_amount"]
            quote_mint = row[f"{quote_leg}_token_address"]
            quote_amt = row[f"{quote_leg}_amount"]
            usd_amt = row[f"{quote_leg}_amount_usd"]
            if not _pos(usd_amt):
                usd_amt = row[f"{target_leg}_amount_usd"]

            total_swaps += 1
            if is_buy:
                buy_count += 1
            else:
                sell_count += 1

            trader = row.get(TRADER)
            if trader:
                traders.add(trader)
                if is_buy:
                    buyers.add(trader)
                else:
                    sellers.add(trader)

            ts_raw = row[TIME]
            ts_us = (ts_raw * ns_per_tick // 1000) if ts_raw is not None else None
            if ts_us is not None:
                if last_swap_us is None or ts_us > last_swap_us:
                    last_swap_us = ts_us
                for idx, cutoff_us in enumerate(win_cutoffs):
                    if ts_us >= cutoff_us:
                        win_swaps[idx] += 1

            is_sol_pair = quote_mint == _SOL and _pos(quote_amt)
            if is_sol_pair:
                if is_buy:
                    buy_sol_vals.append(quote_amt)
                    if trader and trader != creator:
                        non_creator_buyer_sol[trader] += quote_amt
                else:
                    sell_sol_vals.append(quote_amt)
                if ts_us is not None:
                    for idx, cutoff_us in enumerate(win_cutoffs):
                        if ts_us >= cutoff_us:
                            (win_buy_sol if is_buy else win_sell_sol)[idx].append(quote_amt)

                if _pos(base_amt):
                    p_sol = quote_amt / base_amt
                    if _pos(p_sol):
                        if first_sol is None:
                            first_sol = p_sol
                        latest_sol = p_sol
                        ath_sol = p_sol if ath_sol is None else max(ath_sol, p_sol)
                        atl_sol = p_sol if atl_sol is None else min(atl_sol, p_sol)

            if _pos(usd_amt):
                if is_buy:
                    buy_usd_vals.append(usd_amt)
                else:
                    sell_usd_vals.append(usd_amt)
                if _pos(base_amt):
                    p_usd = usd_amt / base_amt
                    if _pos(p_usd):
                        if first_usd is None:
                            first_usd = p_usd
                        latest_usd = p_usd
                        ath_usd = p_usd if ath_usd is None else max(ath_usd, p_usd)
                        atl_usd = p_usd if atl_usd is None else min(atl_usd, p_usd)

            if creator and trader == creator:
                if is_buy:
                    creator_buys += 1
                    if _pos(base_amt):
                        creator_bought_toks.append(base_amt)
                    if is_sol_pair:
                        creator_sol_out.append(quote_amt)
                else:
                    creator_sells += 1
                    if _pos(base_amt):
                        creator_sold_toks.append(base_amt)
                    if is_sol_pair:
                        creator_sol_in.append(quote_amt)
                if ts_us is not None and ts_us >= win_cutoffs[1]:
                    creator_active_5m = True

    buy_sol = fsum(buy_sol_vals)
    sell_sol = fsum(sell_sol_vals)
    tot_sol = buy_sol + sell_sol
    buy_usd = fsum(buy_usd_vals)
    sell_usd = fsum(sell_usd_vals)
    tot_usd = buy_usd + sell_usd

    drawdown = (
        (latest_sol - ath_sol) / ath_sol
        if latest_sol is not None and ath_sol else None
    )
    ret_from_first = (
        latest_sol / first_sol
        if latest_sol is not None and first_sol else None
    )
    bs_ratio = (buy_sol / sell_sol) if sell_sol > 0 else None

    win_vol_sol = []
    win_buy_share = []
    for idx in range(3):
        wb = fsum(win_buy_sol[idx])
        ws = fsum(win_sell_sol[idx])
        wt = wb + ws
        win_vol_sol.append(wt)
        win_buy_share.append((wb / wt) if wt > 0 else None)

    c_bought = fsum(creator_bought_toks)
    c_sold = fsum(creator_sold_toks)
    c_sold_share = (c_sold / c_bought) if c_bought > 0 else None
    c_net_sol = (fsum(creator_sol_in) - fsum(creator_sol_out)) if creator else None

    buyer_vols = sorted(non_creator_buyer_sol.values(), reverse=True)
    tot_nc_buy_sol = fsum(buyer_vols)
    top1 = (buyer_vols[0] / tot_nc_buy_sol) if tot_nc_buy_sol > 0 else None
    top5 = (fsum(buyer_vols[:5]) / tot_nc_buy_sol) if tot_nc_buy_sol > 0 else None
    top10 = (fsum(buyer_vols[:10]) / tot_nc_buy_sol) if tot_nc_buy_sol > 0 else None

    row_out = {
        "token_address": token_address,
        "launch_block_id": launch_block,
        "launch_timestamp": launch_ts,
        "seconds_since_launch": seconds_since_launch,
        "blocks_since_launch": blocks_since_launch,
        "graduated": graduated,
        "total_swap_count": total_swaps,
        "buy_count": buy_count,
        "sell_count": sell_count,
        "unique_traders": len(traders),
        "unique_buyers": len(buyers),
        "unique_sellers": len(sellers),
        "first_price_sol": first_sol,
        "latest_price_sol": latest_sol,
        "ath_price_sol": ath_sol,
        "atl_price_sol": atl_sol,
        "drawdown_from_ath_pct": drawdown,
        "return_from_first_price_multiple": ret_from_first,
        "first_price_usd": first_usd,
        "latest_price_usd": latest_usd,
        "ath_price_usd": ath_usd,
        "atl_price_usd": atl_usd,
        "total_volume_sol": tot_sol,
        "buy_volume_sol": buy_sol,
        "sell_volume_sol": sell_sol,
        "net_buy_volume_sol": buy_sol - sell_sol,
        "buy_sell_volume_ratio": bs_ratio,
        "total_volume_usd": tot_usd,
        "buy_volume_usd": buy_usd,
        "sell_volume_usd": sell_usd,
        "swaps_1m": win_swaps[0],
        "swaps_5m": win_swaps[1],
        "swaps_15m": win_swaps[2],
        "volume_sol_1m": win_vol_sol[0],
        "volume_sol_5m": win_vol_sol[1],
        "volume_sol_15m": win_vol_sol[2],
        "buy_volume_share_1m": win_buy_share[0],
        "buy_volume_share_5m": win_buy_share[1],
        "buy_volume_share_15m": win_buy_share[2],
        "seconds_since_last_swap": ((before_us - last_swap_us) / 1_000_000.0) if last_swap_us is not None else None,
        "creator_buy_count": creator_buys if creator else None,
        "creator_sell_count": creator_sells if creator else None,
        "creator_bought_tokens": c_bought if creator else None,
        "creator_sold_tokens": c_sold if creator else None,
        "creator_sold_share_of_bought": c_sold_share,
        "creator_net_sol": c_net_sol,
        "creator_active_last_5m": creator_active_5m if creator else None,
        "top1_buyer_volume_share": top1,
        "top5_buyer_volume_share": top5,
        "top10_buyer_volume_share": top10,
    }
    return pa.Table.from_pylist([row_out], schema=_SCHEMA)
