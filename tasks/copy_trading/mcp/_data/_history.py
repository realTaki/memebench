"""Point-in-time trading history from an immutable MEMEBench trading export."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
from itertools import groupby
import json
from numbers import Integral
import os
from pathlib import Path
import re
import sqlite3
from typing import TYPE_CHECKING

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.parquet as pq

from ._history_layout import (
    BENCHMARK_PROFILE, BLOCK, INDEX_DIR, INDEX_VERSION, INPUT, MANIFEST, MINT_DB, OUTPUT,
    SCHEMA_FILE, SORT_BLOCK_HISTORY, SORT_HISTORY, TIME, TRADER, bucket_id, bucket_path,
    dataset_directory, footer_fingerprint, trading_files, validate_block_type, validate_profile, validate_schema,
)

if TYPE_CHECKING:
    from ._time_history import CanonicalHistoryReader

_NS_PER_TICK = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_MIN_I64, _MAX_I64 = -(1 << 63), (1 << 63) - 1
CUTOFF_TIMESTAMP_PATTERN = (
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2})"
    r"(?:\.([0-9]{1,9}))?(Z|[+-][0-9]{2}:[0-9]{2})"
)
_ISO = re.compile(CUTOFF_TIMESTAMP_PATTERN)


def _cutoff_ticks(t: str | datetime, unit: str) -> int:
    """Ceiling in original ticks ensures samples just before a fractional t survive."""
    fraction_ns = 0
    if isinstance(t, str):
        match = _ISO.fullmatch(t)
        if not match:
            raise ValueError("t must include seconds and a timezone, e.g. 2026-01-01T12:00:00Z")
        base, fraction, zone = match.groups()
        if zone != "Z" and (int(zone[1:3]) >= 24 or int(zone[4:6]) >= 60):
            raise ValueError("invalid UTC offset in t")
        t = datetime.fromisoformat(base + ("+00:00" if zone == "Z" else zone))
        fraction_ns = int((fraction or "").ljust(9, "0"))
    if not isinstance(t, datetime) or t.utcoffset() is None:
        raise ValueError("t must be a timezone-aware datetime or ISO-8601 string")
    delta = t.astimezone(timezone.utc) - _EPOCH
    ns = (delta.days * 86_400 + delta.seconds) * 1_000_000_000 + delta.microseconds * 1000
    ns += fraction_ns
    return -(-ns // _NS_PER_TICK[unit])


def _validate_address(value: str) -> None:
    if not isinstance(value, str) or not value:
        raise ValueError("address must be a nonempty string")



_TRADING_SUBDIR = re.compile(r"parts-([0-9]{5})-([0-9]{5})")
_TRADING_FILE = re.compile(r"trading__merged__part-([0-9]{5})\.parquet")
_WALLET_SUBDIR = re.compile(r"buckets-([0-9]{4})-([0-9]{4})")
_WALLET_BUCKET = re.compile(r"[0-9]{4}")


def _group_ranges(root: Path, prefix: str, pattern, limit: int):
    """Recognize only the planned single archive namespace layer."""
    spans = []
    for child in sorted(root.glob(f"{prefix}-*")):
        match = pattern.fullmatch(child.name)
        if not match or not child.is_dir() or child.is_symlink():
            raise ValueError(f"unrecognized {prefix} group: {child}")
        low, high = map(int, match.groups())
        if not (0 <= low <= high < limit) or (spans and low <= spans[-1][1]):
            raise ValueError(f"invalid or overlapping {prefix} groups: {child}")
        spans.append((low, high, child))
    return spans


def _nested_trading_files(root: Path) -> list[Path]:
    direct = trading_files(root)
    groups = _group_ranges(root, "parts", _TRADING_SUBDIR, 100_000)
    if direct and groups:
        raise ValueError("mixed flat and grouped canonical trading paths")
    if not groups:
        return direct
    seen = set()
    out = []
    for low, high, folder in groups:
        for path in sorted(folder.iterdir()):
            match = _TRADING_FILE.fullmatch(path.name)
            if (not match or not low <= int(match[1]) <= high or not path.is_file()
                    or path.is_symlink() or path.name in seen):
                raise ValueError(f"invalid or duplicate grouped trading shard: {path}")
            seen.add(path.name)
            out.append(path)
    return out


def _clean_wallet_directories(root: Path, buckets: int) -> dict[int, Path]:
    direct = {}
    groups = _group_ranges(root, "buckets", _WALLET_SUBDIR, buckets)
    if not root.is_dir():
        raise ValueError(f"wallet root missing: {root}")
    for child in sorted(root.iterdir()):
        if _WALLET_BUCKET.fullmatch(child.name):
            n = int(child.name)
            if child.is_symlink() or not child.is_dir() or n >= buckets:
                raise ValueError(f"invalid wallet bucket path: {child}")
            direct[n] = child
        elif not child.name.startswith("buckets-"):
            raise ValueError(f"unrecognized wallet path: {child}")
    if direct and groups:
        raise ValueError("mixed flat and grouped wallet paths")
    if not groups:
        return direct
    out = {}
    for low, high, folder in groups:
        for child in sorted(folder.iterdir()):
            if (not _WALLET_BUCKET.fullmatch(child.name) or not child.is_dir() or child.is_symlink()
                    or not low <= int(child.name) <= high or int(child.name) in out):
                raise ValueError(f"invalid or duplicate grouped wallet bucket: {child}")
            out[int(child.name)] = child
    return out


class HistoryReader:
    """Reuse this object for repeated queries against one immutable source/index pair."""

    def __init__(self, trading_root: Path | str, index_root: Path | str | None = None, *,
                 schema_profile: str = BENCHMARK_PROFILE, wallet_root: Path | str | None = None,
                 clean_layout: bool = False):
        validate_profile(schema_profile)
        self.trading_root = Path(trading_root).resolve()
        self.index_root = (Path(index_root).resolve() if index_root is not None
                           else self.trading_root / INDEX_DIR)
        self.wallet_root = Path(wallet_root).resolve() if wallet_root is not None else None
        self.manifest = json.loads((self.index_root / MANIFEST).read_text(encoding="utf-8"))
        self._wallet_directories = None
        if clean_layout:
            self._wallet_directories = _clean_wallet_directories(
                self.wallet_root, self.manifest["bucket_count"],
            )
        if self.manifest["version"] != INDEX_VERSION:
            raise ValueError("unsupported history index version")
        # Older v1 manifests lack the label. The exact Arrow schema still
        # has to match the requested profile, including for those indexes.
        recorded_profile = self.manifest.get("schema_profile", schema_profile)
        if recorded_profile != schema_profile:
            raise ValueError(
                f"history index profile is {recorded_profile!r}, not {schema_profile!r}; "
                "use a matching source/index pair and explicitly select raw access if needed"
            )
        with (self.index_root / SCHEMA_FILE).open("rb") as file:
            self.schema = pa.ipc.read_schema(file)
        try:
            validate_schema(self.schema, schema_profile)
        except ValueError as exc:
            raise ValueError(f"incompatible history index schema: {exc}") from exc
        self.timestamp_type = self.schema.field(TIME).type

        # Verify source identity once per reader before any query, including
        # negative lookups. Never fall back to a potentially leaky stale index.
        source_files = (_nested_trading_files(self.trading_root) if clean_layout
                        else trading_files(self.trading_root))
        actual = {path.name: path for path in source_files}
        if len(actual) != len(source_files) or set(actual) != set(self.manifest["files"]):
            raise ValueError("trading shard inventory does not match the history index")
        for name, path in actual.items():
            if footer_fingerprint(path) != self.manifest["files"][name]["footer_sha256"]:
                raise ValueError(f"trading shard footer does not match the history index: {name}")
        self._by_filename = actual
        self._source_files = list(actual.values())
        if not self._source_files or not pq.read_schema(self._source_files[0]).equals(
            self.schema, check_metadata=True,
        ):
            raise ValueError("trading shard schema does not match the history index")

    @classmethod
    def from_root(cls, root: Path | str) -> HistoryReader | CanonicalHistoryReader:
        """Open a clean MEMEBench dataset root (the directory containing the canonical dataset)."""
        root = Path(root).resolve()
        datasets = dataset_directory(root)
        trading = datasets / "trading"
        # Canonical artifacts take precedence even while a legacy copy is retained
        # for independent validation. Never mask a missing or stale canonical
        # index by silently switching the source of one of the two query types.
        names = ("trading.parquet", "coin.index", "trader.index")
        artifacts = [trading / name for name in names]
        if any(p.exists() or p.is_symlink() or p.with_suffix(p.suffix + ".partial").exists()
               for p in artifacts):
            missing = [p.name for p in artifacts if not p.is_file()]
            if missing:
                raise FileNotFoundError(f"incomplete canonical trading layout at {trading}: missing {', '.join(missing)}")
            from ._time_history import CanonicalHistoryReader
            reader = CanonicalHistoryReader(artifacts[0])
            try:
                validate_schema(reader.schema, BENCHMARK_PROFILE)
            except BaseException:
                reader.close()
                raise
            return reader
        by_coin = trading / "by_coin"
        by_wallet = trading / "by_wallet"
        if by_coin.exists() or by_wallet.exists():
            return cls(by_coin, by_coin / "index", wallet_root=by_wallet, clean_layout=True)
        # The unmodified Kaggle V6 download uses the original two paths.
        return cls(trading, trading / "index", wallet_root=datasets / "trading_by_wallet",
                   clean_layout=True)

    def _empty(self) -> pa.Table:
        return pa.Table.from_batches([], schema=self.schema)

    def _time_mask(self, stamps, ticks):
        if ticks > _MAX_I64:
            return pc.is_valid(stamps)
        return pc.less(stamps, pa.scalar(ticks, type=self.timestamp_type))

    def _block_cutoff(self, before_block: int) -> pa.Scalar:
        if (isinstance(before_block, bool) or not isinstance(before_block, Integral)
                or not 0 <= before_block <= _MAX_I64):
            raise ValueError("before_block must be a non-negative signed 64-bit integer")
        validate_block_type(self.schema)
        return pa.scalar(int(before_block), type=pa.int64())

    def _mint_history(self, token_address, posting_field, cutoff, row_mask, sort):
        # posting_field is a fixed internal SQLite column name, never caller input.
        sql = """
            SELECT g.filename, g.row_group
            FROM mint_groups AS m JOIN groups AS g ON g.id = m.group_id
            WHERE m.mint = ?
        """
        params = (token_address,)
        if cutoff is not None:
            sql += f" AND m.{posting_field} < ?"
            params += (cutoff,)
        else:
            sql += f" AND m.{posting_field} IS NOT NULL"
        sql += " ORDER BY m.group_id"
        db_file = (self.index_root / MINT_DB).as_uri() + "?mode=ro"
        matches = []
        with closing(sqlite3.connect(db_file, uri=True)) as db:
            for filename, locations in groupby(db.execute(sql, params), key=lambda pair: pair[0]):
                with pq.ParquetFile(self._by_filename[filename]) as source:
                    for _, row_group in locations:
                        table = source.read_row_group(row_group)
                        keys = pc.or_kleene(pc.equal(table[INPUT], token_address),
                                            pc.equal(table[OUTPUT], token_address))
                        selected = table.filter(pc.and_kleene(keys, row_mask(table)))
                        if len(selected):
                            matches.append(selected)
        # No DISTINCT or join expansion: each matching original row is read
        # once, including swaps where the queried mint occurs on both legs.
        return pa.concat_tables(matches).sort_by(sort) if matches else self._empty()

    def read_trading_history(self, token_address: str, t: str | datetime) -> pa.Table:
        """Exact case-sensitive input-token OR output-token match, strictly before t."""
        _validate_address(token_address)
        ticks = _cutoff_ticks(t, self.timestamp_type.unit)
        if ticks <= _MIN_I64:
            return self._empty()
        return self._mint_history(
            token_address, "min_ticks", ticks if ticks <= _MAX_I64 else None,
            lambda table: self._time_mask(table[TIME], ticks), SORT_HISTORY,
        )

    def read_trading_history_before_block(self, token_address: str, before_block: int) -> pa.Table:
        """Exact input-token OR output-token match with block_id strictly below before_block."""
        _validate_address(token_address)
        cutoff = self._block_cutoff(before_block)
        if self.manifest.get("mint_block_postings") is True:
            return self._mint_history(
                token_address, "min_block", cutoff.as_py(),
                lambda table: pc.less(table[BLOCK], cutoff), SORT_BLOCK_HISTORY,
            )

        # Old indexes have no block postings and can omit mint groups with
        # only null timestamps. Scan the bound source, never the old postings.
        dataset = ds.dataset(self._source_files, format="parquet", schema=self.schema)
        membership = (ds.field(INPUT) == token_address) | (ds.field(OUTPUT) == token_address)
        return dataset.to_table(filter=membership & (ds.field(BLOCK) < cutoff)).sort_by(
            SORT_BLOCK_HISTORY,
        )

    def _trader_history(self, trader_address, row_filter, sort):
        bucket = bucket_id(trader_address, self.manifest["bucket_count"])
        path = (self.wallet_root / f"{bucket:04d}" if self.wallet_root is not None
                else bucket_path(self.index_root, bucket))
        expected = self.manifest["trader_buckets"].get(str(bucket), {})
        if self._wallet_directories is not None:
            path = self._wallet_directories.get(bucket)
        candidates = list(path.glob("*.parquet")) if path is not None else []
        if any(not p.is_file() or p.is_symlink() for p in candidates):
            raise ValueError(f"invalid trader bucket Parquet path: {bucket}")
        actual = {p.name: p for p in candidates}
        if set(actual) != set(expected):
            raise ValueError(f"trader bucket files do not match the history index: {bucket}")
        if not actual:
            return self._empty()
        for name, file in actual.items():
            if footer_fingerprint(file) != expected[name]["footer_sha256"]:
                raise ValueError(f"trader bucket footer does not match the history index: {file}")

        # Every run is sorted by trader/time. Arrow uses Parquet min/max to
        # prune unrelated groups in the *one* routed bucket, then filters rows.
        dataset = ds.dataset(sorted(actual.values()), format="parquet", schema=self.schema)
        where = (ds.field(TRADER) == trader_address) & row_filter
        return dataset.to_table(filter=where).sort_by(sort)

    def get_history_of_trader(self, trader_address: str, t: str | datetime) -> pa.Table:
        """Exact case-sensitive trader match across all coins, strictly before t."""
        _validate_address(trader_address)
        ticks = _cutoff_ticks(t, self.timestamp_type.unit)
        if ticks <= _MIN_I64:
            return self._empty()
        row_filter = (ds.field(TIME) < pa.scalar(ticks, type=self.timestamp_type)
                      if ticks <= _MAX_I64 else ds.field(TIME).is_valid())
        return self._trader_history(trader_address, row_filter, SORT_HISTORY)

    def get_history_of_trader_before_block(self, trader_address: str, before_block: int) -> pa.Table:
        """Exact trader match across all coins with block_id strictly below before_block."""
        _validate_address(trader_address)
        cutoff = self._block_cutoff(before_block)
        return self._trader_history(trader_address, ds.field(BLOCK) < cutoff, SORT_BLOCK_HISTORY)


@lru_cache(maxsize=4)
def _configured_reader(source: Path, index: Path | None) -> HistoryReader:
    return HistoryReader(source, index)


@lru_cache(maxsize=4)
def _configured_root_reader(root: Path) -> HistoryReader | CanonicalHistoryReader:
    return HistoryReader.from_root(root)


def _reader_for_environment() -> HistoryReader | CanonicalHistoryReader:
    root = os.environ.get("MEMEBENCH_ROOT")
    if root:
        return _configured_root_reader(Path(root).resolve())
    source = os.environ.get("MEMEBENCH_SLIM_DIR")
    if source:
        index = os.environ.get("MEMEBENCH_HISTORY_INDEX")
        return _configured_reader(Path(source).resolve(), Path(index).resolve() if index else None)
    return _configured_root_reader(Path(__file__).resolve().parents[4])


def read_trading_history(token_address: str, t: str | datetime) -> pa.Table:
    """Read a token's benchmark history from the configured or colocated dataset root."""
    return _reader_for_environment().read_trading_history(token_address, t)


def get_history_of_trader(trader_address: str, t: str | datetime) -> pa.Table:
    """Read a trader's benchmark history from the configured or colocated dataset root."""
    return _reader_for_environment().get_history_of_trader(trader_address, t)



def read_trading_history_before_block(token_address: str, before_block: int) -> pa.Table:
    """Read a token's benchmark history using the strict block cutoff."""
    return _reader_for_environment().read_trading_history_before_block(token_address, before_block)


def get_history_of_trader_before_block(trader_address: str, before_block: int) -> pa.Table:
    """Read a trader's benchmark history using the strict block cutoff."""
    return _reader_for_environment().get_history_of_trader_before_block(trader_address, before_block)
