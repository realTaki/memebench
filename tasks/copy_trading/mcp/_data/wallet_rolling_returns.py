# Paper Table 1 / authors ml_features.py:55–91: windows use project starts.
# Here completed SOL rounds define the closed cohort. Mean/window returns are gross USD
# multiples, while volatility and t-stat use net USD returns; open rounds stay separate.
# Paper: Table 1 uses trader experience/returns and elapsed time from first/last trades.
# Upstream: scripts/ml_features.py:55-91 sorts project rows by start date; num_trades
# counts projects, and recency uses the latest project start, not the last swap.
# MEMEBench: select project-start recency and observed, closed SOL swap rounds
# before the decision. Count an eligible mint once at its first closed round.
# Keep the source +1 scale for displayed means; use net returns for s.d. and t.

"""Point-in-time realized swap returns, closed projects, and open positions in SOL and USD."""

from collections import Counter, defaultdict
from math import fsum, isclose, isfinite, sqrt
from statistics import mean, median, stdev
from typing import NamedTuple

import pyarrow as pa
import pyarrow.dataset as ds

from ._history import _cutoff_ticks
from ._history_layout import IDENTITY, dataset_directory
from .token_history import token_history
from .wallet_history import wallet_history

SOL = "So11111111111111111111111111111111111111112"
# Upstream Trader.build_meme_profits (environ/trader_analyzer.py:61-69)
# totals USD cash flows per mint. Here the first sale leaving at most 1%
# of a round's peak settles that round. A later purchase starts a new cost
# basis. Aggregate the completed rounds for the project's historical return.
_CLOSE_FRACTION = 0.01
_BREAK_EVEN_USD = 1e-8
_SWAP_COLUMNS = (
    "block_id", "block_timestamp", "input_token_address", "output_token_address",
    "input_amount", "output_amount", "input_amount_usd", "output_amount_usd",
)

_CLOSED_PROJECTS_SCHEMA = pa.schema([
    ("token_address", pa.string()),
    ("first_buy_timestamp", pa.string()),
    ("last_close_timestamp", pa.string()),
    ("hold_seconds", pa.float64()),
    ("closed_round_count", pa.int64()),
    ("buy_cost_usd", pa.float64()),
    ("sell_proceeds_usd", pa.float64()),
    ("realized_profit_usd", pa.float64()),
    ("return_multiple_usd", pa.float64()),
    ("buy_cost_sol", pa.float64()),
    ("sell_proceeds_sol", pa.float64()),
    ("realized_profit_sol", pa.float64()),
    ("return_multiple_sol", pa.float64()),
])

_OPEN_POSITIONS_SCHEMA = pa.schema([
    ("token_address", pa.string()),
    ("first_buy_timestamp", pa.string()),
    ("quantity", pa.float64()),
    ("mark_timestamp", pa.string()),
    ("mark_block", pa.int64()),
    ("buy_cost_usd", pa.float64()),
    ("sell_proceeds_usd", pa.float64()),
    ("unit_price_usd", pa.float64()),
    ("market_value_usd", pa.float64()),
    ("return_multiple_usd", pa.float64()),
    ("buy_cost_sol", pa.float64()),
    ("sell_proceeds_sol", pa.float64()),
    ("unit_price_sol", pa.float64()),
    ("market_value_sol", pa.float64()),
    ("return_multiple_sol", pa.float64()),
])


def _valid(amount):
    return amount is not None and isfinite(amount) and amount > 0


def _percentile(sorted_vals, q):
    n = len(sorted_vals)
    if n == 0:
        return None
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * q
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


class _Cash(NamedTuple):
    usd: float | None
    sol: float | None

    def share(self, fraction):
        if fraction == 0:
            return _Cash(0., 0.)
        return _Cash(*(v * fraction if v is not None else None for v in self))


def _total(values):
    values = list(values)
    return None if None in values else fsum(values)


def _sum_cash(flows):
    flows = list(flows)
    return _Cash(_total(c.usd for c in flows), _total(c.sol for c in flows))


def _swap_amounts(row, buy):
    quote, base = ("input", "output") if buy else ("output", "input")
    sol = row[f"{quote}_amount"]
    usd = row[f"{quote}_amount_usd"]
    if not _valid(usd):
        usd = row[f"{base}_amount_usd"]
    return row[f"{base}_amount"], _Cash(usd if _valid(usd) else None,
                                         sol if _valid(sol) else None)


def _latest_mark(reader, mint, before, before_block):
    # Open-position marks are additional MEMEBench evidence. Upstream tracks
    # buy costs and sale receipts. We value the remaining quantity in SOL
    # and USD using the latest visible market swap with a valid SOL price.
    columns = [*_SWAP_COLUMNS, IDENTITY]

    def price(row):
        pair = row["input_token_address"], row["output_token_address"]
        if pair not in ((SOL, mint), (mint, SOL)):
            return None
        qty, cash = _swap_amounts(row, pair[0] == SOL)
        if not _valid(qty) or cash.sol is None or not _valid(cash.sol / qty):
            return None
        usd = cash.usd / qty if cash.usd is not None else None
        return _Cash(usd if _valid(usd) else None, cash.sol / qty)

    quoted_lookup = getattr(reader, "latest_coin_match_with_quote", None)
    lookup = getattr(reader, "latest_coin_match", None)
    if lookup is not None:
        if quoted_lookup is not None:
            row = quoted_lookup(mint, SOL, before, before_block, columns, lambda row: price(row) is not None)
        else:
            row = lookup(mint, before, before_block, columns, lambda row: price(row) is not None)
        if row is not None:
            return row["block_timestamp"].isoformat(), row["block_id"], price(row)
    else:
        rows = token_history(reader, mint, before, before_block=before_block)
        order = ("block_timestamp", "block_id", IDENTITY)
        rows = rows.select(columns).sort_by([(k, "descending") for k in order])
        for batch in rows.to_batches(max_chunksize=256):
            for row in batch.to_pylist():
                prices = price(row)
                if prices is not None:
                    return row["block_timestamp"].isoformat(), row["block_id"], prices
    return None, None, _Cash(None, None)


def _visible_catalog(root, before, before_block):
    table = ds.dataset(dataset_directory(root) / "launches" / "launches.parquet", format="parquet")
    dtype = table.schema.field("launch_timestamp").type
    ticks = _cutoff_ticks(before, dtype.unit)
    f = ds.field("launch_timestamp").is_valid()
    if ticks <= -(2**63):
        return set()
    if ticks <= 2**63 - 1:
        f &= ds.field("launch_timestamp") < pa.scalar(ticks, type=dtype)
    if before_block is not None:
        f &= ds.field("launch_block_id") < pa.scalar(int(before_block), type=pa.int64())
    return set(table.to_table(columns=["token_address"], filter=f)["token_address"].to_pylist())


def _at_close(balance, peak):
    threshold = _CLOSE_FRACTION * peak
    return balance <= threshold or isclose(balance, threshold, rel_tol=1e-12)


def _settle_rounds(swaps):
    """Settle sold-down rounds and track any later cash recovered from dust."""
    by_block = defaultdict(list)
    for block, stamp, buy, qty, cash in swaps:
        by_block[block].append((stamp, buy, qty, cash))

    closed = []
    dust = balance = peak_low = peak_high = 0.0
    recovered = []
    costs, proceeds = [], []
    started = None
    reason = None
    for block in sorted(by_block):
        events = by_block[block]
        bought = fsum(qty for _, buy, qty, _ in events if buy)
        sold = fsum(qty for _, buy, qty, _ in events if not buy)
        sale = _sum_cash(cash for _, buy, _, cash in events if not buy)
        tolerance = max(1e-9, 1e-9 * max(peak_high, sold))
        if sold and ((not costs and not dust) or sold > balance + dust + tolerance):
            reason = "unmatched_or_ambiguous_block_order"
            break
        if bought and sold and _at_close(balance - sold, peak_high):
            # Selling first could close the round or consume old dust.
            reason = "unmatched_or_ambiguous_block_order"
            break
        active_sold = min(sold, balance)
        if sold > active_sold and dust:
            # Active inventory is sold first. Excess units recover cash from
            # previous closed rounds, whose purchase cost was already booked.
            dust_sold = sold - active_sold
            recovered.append(sale.share(dust_sold / sold))
            sale = sale.share(active_sold / sold)
            dust = max(0.0, dust - dust_sold)
        if not costs and not bought:
            continue
        if not costs:
            started = min(stamp for stamp, _, _, _ in events)
        costs.extend(cash for _, buy, _, cash in events if buy)
        proceeds.append(sale)
        # Buys and sells in a mixed block may have occurred in either order.
        peak_high = max(peak_high, balance + bought)
        balance = fsum((balance, bought, -active_sold))
        peak_low = max(peak_low, balance)
        if sold and _at_close(balance, peak_low):
            closed_at = max(stamp for stamp, buy, _, _ in events if not buy)
            closed.append((started, closed_at, _sum_cash(costs), _sum_cash(proceeds)))
            dust += balance
            balance = peak_low = peak_high = 0.0
            costs, proceeds = [], []
            started = None
        elif sold and _at_close(balance, peak_high):
            reason = "unmatched_or_ambiguous_block_order"
            break

    open_round = (started, balance, _sum_cash(costs), _sum_cash(proceeds)) if costs and reason is None else None
    return closed, _sum_cash(recovered), open_round, reason


def _open_positions(rounds, unresolved_count, mark_for, *, include_positions=False):
    result = {"token_count": len(rounds), "unresolved_token_count": unresolved_count}
    positions = []
    # Sort open positions newest-first by round start, then token_address for determinism.
    ordered_rounds = sorted(rounds, key=lambda item: (item[1][0], item[0]), reverse=True)
    for mint, (started, qty, costs, proceeds) in ordered_rounds:
        stamp, block, prices = mark_for(mint)
        position = {
            "token_address": mint,
            "first_buy_timestamp": started.isoformat() if started is not None else None,
            "quantity": qty,
            "mark_timestamp": stamp,
            "mark_block": block,
        }
        for unit, cost, received, price in zip(_Cash._fields, costs, proceeds, prices):
            value = qty * price if price is not None else None
            gross = received + value if received is not None and value is not None else None
            position.update({
                f"buy_cost_{unit}": cost, f"sell_proceeds_{unit}": received,
                f"unit_price_{unit}": price, f"market_value_{unit}": value,
                f"return_multiple_{unit}": gross / cost if gross is not None and cost else None,
            })
        positions.append(position)
    if include_positions:
        result["positions"] = positions
    for unit in _Cash._fields:
        for field in ("buy_cost", "sell_proceeds", "market_value"):
            key = f"{field}_{unit}"
            result[key] = _total(p[key] for p in positions) if positions else None
        cost = result[f"buy_cost_{unit}"]
        received = result[f"sell_proceeds_{unit}"]
        value = result[f"market_value_{unit}"]
        result[f"return_multiple_{unit}"] = (
            (received + value) / cost if cost and received is not None and value is not None else None
        )
    return result, positions


def _summarize(rows, catalog, before, *, mark_for, exclude_token=None,
               include_open_positions=False, mark_open_positions=True):
    projects = defaultdict(list)
    invalid = {}
    missing_usd = set()
    for row in rows:
        src, dst = row["input_token_address"], row["output_token_address"]
        mints = ({src, dst} & catalog) - {None, SOL, exclude_token}
        if not mints:
            continue
        if len(mints) != 1 or (src != SOL and dst != SOL):
            for mint in mints:
                invalid[mint] = "unsupported_swap_pair"
            continue
        mint = next(iter(mints))
        buy = src == SOL
        qty, cash = _swap_amounts(row, buy)
        block, stamp = row["block_id"], row["block_timestamp"]
        if not _valid(qty) or block is None or stamp is None:
            invalid.setdefault(mint, "missing_or_invalid_swap_data")
            continue
        if cash.usd is None:
            missing_usd.add(mint)
        projects[mint].append((block, stamp, buy, qty, cash))

    excluded = Counter(invalid.values())
    eligible = []
    open_rounds = []
    unresolved_round_count = 0
    closed_round_count = 0
    realized_profits = []
    realized_sol = []
    for mint, swaps in projects.items():
        if mint in invalid:
            continue
        closed, recovered, open_round, reason = _settle_rounds(swaps)
        if open_round is not None:
            open_rounds.append((mint, open_round))
        if reason is not None:
            unresolved_round_count += 1
        # Preserve the original complete-USD cohort for the paper's statistics.
        if mint in missing_usd:
            excluded["missing_or_invalid_swap_data"] += 1
            continue
        if not closed:
            excluded[reason or "unclosed_or_unmatched"] += 1
            continue
        cost = fsum(round_cost.usd for _, _, round_cost, _ in closed)
        sales_usd = fsum(proceeds.usd for _, _, _, proceeds in closed) + recovered.usd
        profit = sales_usd - cost
        ret = profit / cost
        if not isfinite(ret):
            excluded["invalid_return"] += 1
            continue
        sol_cost = _total(c.sol for _, _, c, _ in closed)
        sol_sales_raw = _total(s.sol for _, _, _, s in closed)
        sol_sales = None if None in (sol_sales_raw, recovered.sol) else fsum((sol_sales_raw, recovered.sol))
        sol_profit = None if None in (sol_cost, sol_sales) else fsum((sol_sales, -sol_cost))
        sol_mult = (sol_sales / sol_cost) if (sol_cost and sol_sales is not None) else None
        first_buy = closed[0][0]
        last_close = closed[-1][1]
        hold_sec = (_cutoff_ticks(last_close, "ms") - _cutoff_ticks(first_buy, "ms")) / 1000.0
        detail = {
            "token_address": mint,
            "first_buy_timestamp": first_buy.isoformat(),
            "last_close_timestamp": last_close.isoformat(),
            "hold_seconds": hold_sec,
            "closed_round_count": len(closed),
            "buy_cost_usd": cost,
            "sell_proceeds_usd": sales_usd,
            "realized_profit_usd": profit,
            "return_multiple_usd": 1.0 + ret,
            "buy_cost_sol": sol_cost,
            "sell_proceeds_sol": sol_sales,
            "realized_profit_sol": sol_profit,
            "return_multiple_sol": sol_mult,
        }
        eligible.append((first_buy, mint, ret, detail))
        realized_profits.append(profit)
        realized_sol.append(sol_profit)
        closed_round_count += len(closed)

    eligible.sort(key=lambda x: (x[0], x[1]), reverse=True)
    net_returns = [x[2] for x in eligible]
    closed_details = [x[3] for x in eligible]
    n = len(net_returns)
    mean_net_return = mean(net_returns) if n else None
    std = stdev(net_returns) if n >= 2 else None
    t = mean_net_return / (std / sqrt(n)) if std and std > 0 else None

    # Distribution & sizing stats over closed projects.
    multiples_sorted = sorted(1.0 + r for r in net_returns)
    win_count = sum(1 for d in closed_details if d["realized_profit_usd"] > _BREAK_EVEN_USD)
    loss_count = sum(1 for d in closed_details if d["realized_profit_usd"] < -_BREAK_EVEN_USD)
    be_count = n - win_count - loss_count
    gross_wins = fsum(d["realized_profit_usd"] for d in closed_details if d["realized_profit_usd"] > 0)
    gross_losses = fsum(-d["realized_profit_usd"] for d in closed_details if d["realized_profit_usd"] < 0)
    profit_factor = (gross_wins / gross_losses) if gross_losses > 0 else None
    buy_costs = [d["buy_cost_usd"] for d in closed_details]
    holds = [d["hold_seconds"] for d in closed_details if d["hold_seconds"] is not None]

    # Unix milliseconds with a timezone-aware datetime, independent of local TZ.
    before_ms = _cutoff_ticks(before, "ms")
    age = lambda stamp: (before_ms - _cutoff_ticks(stamp, "ms")) / 1000
    recent = {}
    for lo, hi in ((0, 5), (5, 10), (10, 15)):
        window = net_returns[lo:hi]
        recent[f"positions_{lo + 1}_{hi}"] = {
            "count": len(window), "mean_return": 1 + mean(window) if window else None,
        }

    if mark_open_positions:
        open_summary, open_positions = _open_positions(
            open_rounds, unresolved_round_count, mark_for, include_positions=include_open_positions
        )
    else:
        open_summary = {"token_count": len(open_rounds), "unresolved_token_count": unresolved_round_count}
        open_positions = []
    summary = {
        "definition": "closed_sol_swap_rounds_v2",
        "close_fraction_of_peak": _CLOSE_FRACTION,
        "return_unit": "multiple",
        "closed_token_count": n,
        "closed_round_count": closed_round_count,
        "win_count": win_count,
        "loss_count": loss_count,
        "break_even_count": be_count,
        "win_rate": (win_count / n) if n else None,
        "realized_profit_usd": fsum(realized_profits) if n else None,
        "realized_profit_sol": _total(realized_sol) if realized_sol else None,
        "profit_factor_usd": profit_factor,
        "open_rounds": open_summary,
        "mean_return": 1 + mean_net_return if n else None,
        "median_return": median(multiples_sorted) if n else None,
        "p25_return": _percentile(multiples_sorted, 0.25),
        "p75_return": _percentile(multiples_sorted, 0.75),
        "min_return": multiples_sorted[0] if n else None,
        "max_return": multiples_sorted[-1] if n else None,
        "std_return": std,
        "return_t_stat": t if t is not None and isfinite(t) else None,
        "latest_project_return": 1 + net_returns[0] if n else None,
        "median_buy_cost_usd": median(buy_costs) if buy_costs else None,
        "mean_buy_cost_usd": mean(buy_costs) if buy_costs else None,
        "median_hold_seconds": median(holds) if holds else None,
        "mean_hold_seconds": mean(holds) if holds else None,
        "seconds_since_first_project_buy": age(eligible[-1][0]) if n else None,
        "seconds_since_latest_project_buy": age(eligible[0][0]) if n else None,
        "windows": recent,
        "excluded_projects": dict(sorted(excluded.items())),
    }
    return summary, closed_details, open_positions


def wallet_settlement(reader, root, wallet_address, before, *, before_block=None,
                      exclude_token=None, include_open_positions=False, mark_open_positions=True):
    """Compute settled closed projects, open positions, and rolling summary in one pass."""
    rows = wallet_history(reader, wallet_address, before, before_block=before_block, columns=_SWAP_COLUMNS)
    catalog = _visible_catalog(root, before, before_block)

    def mark_for(mint):
        return _latest_mark(reader, mint, before, before_block)

    summary, closed_details, open_positions = _summarize(
        rows.select(_SWAP_COLUMNS).to_pylist(), catalog, before,
        mark_for=mark_for, exclude_token=exclude_token,
        include_open_positions=include_open_positions,
        mark_open_positions=mark_open_positions,
    )
    return {
        "summary": summary,
        "closed_projects": pa.Table.from_pylist(closed_details, schema=_CLOSED_PROJECTS_SCHEMA),
        "open_positions": pa.Table.from_pylist(open_positions, schema=_OPEN_POSITIONS_SCHEMA),
    }


def wallet_rolling_returns(reader, root, wallet_address, before, *, before_block=None,
                           exclude_token=None, include_open_positions=False):
    """Summarize closed rounds and open-position totals in the visible ledger.

    Only tokens with an observable launch are eligible. Mean, median, and latest
    returns are USD proceeds-to-cost multiples of all closed rounds per token.
    Standard deviation and t-statistic use net returns. Open rounds use the
    latest visible market SOL-pair trade for marks; per-position rows are served
    by wallet_open_positions to keep this summary bounded in size.
    """
    return wallet_settlement(
        reader, root, wallet_address, before, before_block=before_block,
        exclude_token=exclude_token, include_open_positions=include_open_positions,
    )["summary"]


def wallet_closed_projects(reader, root, wallet_address, before, *, before_block=None,
                           exclude_token=None):
    """Return per-token realized closed-project rows, newest first."""
    return wallet_settlement(
        reader, root, wallet_address, before, before_block=before_block,
        exclude_token=exclude_token,
    )["closed_projects"]


def wallet_open_positions(reader, root, wallet_address, before, *, before_block=None,
                          exclude_token=None):
    """Return per-token open-position rows with point-in-time marks, newest first."""
    return wallet_settlement(
        reader, root, wallet_address, before, before_block=before_block,
        exclude_token=exclude_token,
    )["open_positions"]
