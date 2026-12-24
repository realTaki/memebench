"""Evaluator-owned pre-cutoff event features for Copy Trading V2, never a dataset mount.

Select fixed historical excerpts using on-chain time and block only. This is an
event-time reconstruction, not a claim about ingestion, finality, or available USD prices.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from math import isfinite
from typing import NamedTuple

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .intake import TRADE, require, utc

SOL = "So11111111111111111111111111111111111111112"
FIT_DAYS = 7
FIT_WINDOW_MINUTES = 10
FIT_MAX_ROWS = 4096
FIT_DEFAULT_ROWS = 1792
FIT_PAGE = 32
FIT_PAGE_ATTEMPTS = 2
MAX_TRADE_GROUPS = 24
MAX_PROJECTED_BYTES = 96 * 1024**2
MAX_SOURCE_ROWS = 1_024_000
MAX_LAUNCH_ROWS = 100_000
PROVENANCE = "recorded_chain_event_time_only"
LAUNCHES = "launches/launches.parquet"
TRADE_TIMES = "block_timestamp"
TRADE_BLOCKS = "block_id"
TRADE_FIELDS = (TRADE_TIMES, TRADE_BLOCKS, "trader_address",
                "input_token_address", "output_token_address", "input_amount", "output_amount")
LAUNCH_FIELDS = ("token_address", "launch_timestamp", "launch_block_id")


def _amount(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def _address(value):
    return (type(value) is str and 32 <= len(value) <= 44
            and value.isascii() and value.isalnum())


class FitEvent(NamedTuple):
    time: datetime
    block: int
    wallet: str
    mint: str
    side: str
    token_amount: float
    sol_amount: float

    def visible(self):
        return {"recorded_swap_time": self.time.isoformat(), "recorded_swap_block": self.block,
                "wallet_address": self.wallet, "token_address": self.mint, "side": self.side,
                "token_amount": self.token_amount, "sol_amount": self.sol_amount}


class FitData(NamedTuple):
    """Immutable selected history; already verified, with no link to the live roster."""

    cutoff: datetime
    before_block: int
    events: tuple[FitEvent, ...]

    def validate(self, cutoff, before_block):
        require(self.cutoff == utc(cutoff) and type(self.before_block) is int
                and self.before_block == before_block, "fit data cutoff mismatch")
        require(type(self.events) is tuple and 0 < len(self.events) <= FIT_MAX_ROWS
                and all(type(e) is FitEvent and isinstance(e.time, datetime)
                        and e.time.utcoffset() == timedelta(0) and e.time < self.cutoff
                        and type(e.block) is int and 0 <= e.block < self.before_block
                        and _address(e.wallet) and _address(e.mint) and e.mint != SOL
                        and e.side in ("buy", "sell") and _amount(e.token_amount) and _amount(e.sol_amount)
                        for e in self.events), "fit events violate the projection or cutoff")
        require(all((a.time, a.block) <= (b.time, b.block) for a, b in zip(self.events, self.events[1:])),
                "fit events are not in recorded order")

    @classmethod
    def from_release(cls, mounts, cutoff, before_block, *, limit=FIT_DEFAULT_ROWS):
        """Select history only from the pinned shared mount; never resolve the examples mount."""
        cutoff = utc(cutoff)
        require(type(before_block) is int and 0 <= before_block < 2**63,
                "invalid fit cutoff block")
        require(type(limit) is int and FIT_DAYS <= limit <= FIT_MAX_ROWS, "wrong fit data budget")
        windows = _windows(cutoff)
        launches = _launches(mounts.shared / LAUNCHES, cutoff, before_block)
        with pq.ParquetFile(mounts.shared / TRADE) as f:
            _check_trade_schema(f)
            membership, candidates = _groups(f, windows)
            require(0 < len(membership) <= MAX_TRADE_GROUPS and candidates <= MAX_SOURCE_ROWS,
                    "fit source exceeds budget or has no complete time index")
            column_ids = [f.schema.names.index(name) for name in TRADE_FIELDS]
            projected = sum(f.metadata.row_group(g).column(i).total_compressed_size
                            for g in membership for i in column_ids)
            require(0 < projected <= MAX_PROJECTED_BYTES, "fit data source read budget exceeded")
            choices = [[] for _ in windows]
            for g, indices in membership.items():
                table = f.read_row_group(g, columns=list(TRADE_FIELDS), use_threads=False)
                for i in indices:
                    lo, hi = windows[i]
                    rows = _fit_rows(table, lo, hi, before_block)
                    choices[i].extend(event for row in rows.to_pylist()
                                      if (event := _to_event(row, launches)) is not None)
        events = []
        q, r = divmod(limit, FIT_DAYS)
        for i, group in enumerate(choices):
            quota = q + (i >= FIT_DAYS - r)
            group.sort(key=lambda e: (e.time, e.block))
            events.extend(_even(group, quota))
        data = cls(cutoff, before_block, tuple(events))
        data.validate(cutoff, before_block)
        return data


def _windows(cutoff):
    # Fixed samples from each of seven days, independent of target tokens, wallets and outcomes.
    ends = [cutoff - timedelta(days=d) for d in reversed(range(FIT_DAYS))]
    return [(end - timedelta(minutes=FIT_WINDOW_MINUTES), end) for end in ends]


def _even(events, quota):
    if len(events) <= quota:
        return events
    return [events[((2 * i + 1) * len(events)) // (2 * quota)] for i in range(quota)]


def _launches(path, cutoff, before_block):
    with pq.ParquetFile(path) as f:
        require(f.metadata.num_rows <= MAX_LAUNCH_ROWS, "fit launch index exceeds budget")
        schema = f.schema_arrow
        require(schema.get_field_index("token_address") >= 0
                and schema.field("token_address").type == pa.string()
                and schema.get_field_index("launch_timestamp") >= 0
                and pa.types.is_timestamp(schema.field("launch_timestamp").type)
                and schema.field("launch_timestamp").type.tz == "UTC"
                and schema.get_field_index("launch_block_id") >= 0
                and schema.field("launch_block_id").type == pa.int64(),
                "fit launch index schema mismatch")
        t, b = schema.field("launch_timestamp").type, schema.field("launch_block_id").type
        page = f.read(columns=list(LAUNCH_FIELDS), use_threads=False)
    mask = pc.and_kleene(pc.less(page["launch_timestamp"], pa.scalar(cutoff, type=t)),
                        pc.less(page["launch_block_id"], pa.scalar(before_block, type=b)))
    mints = {}
    for row in page.filter(pc.fill_null(mask, False)).to_pylist():
        mint, stamp, block = (row[k] for k in LAUNCH_FIELDS)
        require(_address(mint) and mint not in mints and type(block) is int and block >= 0,
                "fit launch identity is invalid or ambiguous")
        mints[mint] = (utc(stamp), block)
    require(bool(mints), "fit launch index has no pre-cutoff rows")
    return mints


def _check_trade_schema(f):
    expected = {TRADE_TIMES: pa.timestamp("ms", tz="UTC"), TRADE_BLOCKS: pa.int64(),
                "trader_address": pa.string(), "input_token_address": pa.string(),
                "output_token_address": pa.string(), "input_amount": pa.float64(),
                "output_amount": pa.float64()}
    require(all(k in f.schema_arrow.names and f.schema_arrow.field(k).type == v
                for k, v in expected.items()), "fit event schema mismatch")


def _groups(f, windows):
    result = {}
    rows = 0
    column = f.schema.names.index(TRADE_TIMES)
    for g in range(f.num_row_groups):
        meta = f.metadata.row_group(g)
        stats = meta.column(column).statistics
        require(stats is not None and stats.has_min_max and stats.null_count == 0,
                "fit data requires complete row-group event time statistics")
        hits = [i for i, (lo, hi) in enumerate(windows) if stats.min < hi and stats.max >= lo]
        if hits:
            result[g] = hits
            rows += meta.num_rows
    return result, rows


def _fit_rows(page, start, stop, before_block):
    ts, bs = page[TRADE_TIMES], page[TRADE_BLOCKS]
    mask = pc.and_kleene(pc.and_kleene(pc.greater_equal(ts, pa.scalar(start, type=ts.type)),
                                     pc.less(ts, pa.scalar(stop, type=ts.type))),
                        pc.and_kleene(pc.greater_equal(bs, pa.scalar(0, type=bs.type)),
                                     pc.less(bs, pa.scalar(before_block, type=bs.type))))
    return page.filter(pc.fill_null(mask, False))


def _to_event(row, launches):
    t, b, wallet, src, dst, a, z = (row[field] for field in TRADE_FIELDS)
    if src == SOL and dst != SOL:
        mint, side, token_amount, sol_amount = dst, "buy", z, a
    elif dst == SOL and src != SOL:
        mint, side, token_amount, sol_amount = src, "sell", a, z
    else:
        return None
    launch = launches.get(mint)
    if (launch is None or not (launch[0] < t and launch[1] < b) or not _address(wallet)
            or not _amount(token_amount) or not _amount(sol_amount)):
        return None
    return FitEvent(utc(t), b, wallet, mint, side, token_amount, sol_amount)
