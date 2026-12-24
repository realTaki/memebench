"""History reader for one immutable canonical Parquet and two exact row indexes.

Local public functions select this backend via HistoryReader.from_root. Method names,
strict cutoff filters, output columns and time/block ordering match HistoryReader.
"""
from __future__ import annotations
from bisect import bisect_left, bisect_right
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import mmap
from pathlib import Path
import sys
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from ...inputs import input_path
from ._row_index_format import MAGIC, HEADER, U64, layout
from ._history_layout import (
    TIME, BLOCK, IDENTITY, TRADER, SORT_BLOCK_HISTORY, bucket_id, footer_fingerprint,
)
from ._history import HistoryReader, _validate_address, _cutoff_ticks, _MIN_I64, _MAX_I64

_TRADER_SIDECAR_DIR = "trader_swaps"
_TRADER_SIDECAR_VERSION = 1


class Postings:
    def __init__(self, path, rows, fp):
        self.file = input_path(path).open('rb')
        self.mm = None
        try:
            self.mm = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
            tag, version, self.width, n, self.keys, self.npost, stored = HEADER.unpack_from(self.mm, 0)
            if (tag != MAGIC or version != 1 or n != rows or stored != fp or not 0 < self.width <= 1024):
                raise ValueError('index identity or format mismatch')
            self.names, self.offsets, self.rows, size = layout(self.width, self.keys, self.npost)
            if size != len(self.mm):
                raise ValueError('index length mismatch')
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.mm is not None:
            self.mm.close()
            self.mm = None
        self.file.close()

    def locate(self, key):
        raw = key.encode()
        if len(raw) > self.width or b'\0' in raw:
            return 0, 0
        raw = raw.ljust(self.width, b'\0')
        lo, hi = 0, self.keys
        while lo < hi:
            i = (lo + hi) // 2
            start = self.names + i * self.width
            val = self.mm[start:start + self.width]
            if val < raw:
                lo = i + 1
            elif val > raw:
                hi = i
            else:
                l = U64.unpack_from(self.mm, self.offsets + 8 * i)[0]
                r = U64.unpack_from(self.mm, self.offsets + 8 * (i + 1))[0]
                if not 0 <= l <= r <= self.npost:
                    raise ValueError('invalid posting extent')
                return l, r
        return 0, 0

    def groups(self, key, starts, max_row):
        l, r = self.locate(key)
        with memoryview(self.mm)[self.rows + l * 4:self.rows + r * 4].cast('I') as ids:
            pos = 0
            last = bisect_left(ids, max_row)
            while pos < last:
                rg = bisect_right(starts, ids[pos]) - 1
                end = bisect_left(ids, starts[rg + 1], pos, last)
                if end <= pos:
                    raise ValueError('invalid row ID')
                # Return a normal Python-owned Arrow buffer. It never pins the mmap.
                buf = pa.py_buffer(ids[pos:end].tobytes())
                sub = pa.Array.from_buffers(pa.uint32(), end - pos, [None, buf])
                yield rg, pc.subtract(sub, pa.scalar(starts[rg], type=pa.uint32()))
                pos = end


class _TraderSidecar:
    """Cryptographically bound, trader-clustered Parquet sidecar for projected wallet queries."""

    def __init__(self, directory: Path, source_fp_hex: str, source_rows: int, resources: ExitStack):
        manifest_path = directory / "manifest.json"
        if directory.is_symlink() or manifest_path.is_symlink():
            raise ValueError("sidecar directory and manifest must be local")
        doc = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (not isinstance(doc, dict) or not isinstance(doc.get("buckets"), dict)
                or doc.get("version") != _TRADER_SIDECAR_VERSION
                or doc.get("source_footer_sha256") != source_fp_hex
                or doc.get("source_rows") != source_rows
                or type(doc.get("bucket_count")) is not int
                or doc["bucket_count"] < 1):
            raise ValueError("trader sidecar manifest does not match trading.parquet")
        cols = doc.get("columns")
        if (not isinstance(cols, list) or not all(isinstance(c, str) for c in cols)
                or not {TRADER, TIME, BLOCK}.issubset(cols)):
            raise ValueError("trader sidecar missing required key columns")
        self.dir = directory
        self.bucket_count = doc["bucket_count"]
        self.columns = frozenset(cols)
        self.buckets_meta = doc["buckets"]
        self._resources = resources
        self._open_buckets: dict[int, tuple[pq.ParquetFile, list[tuple]]] = {}

    def _bucket(self, b: int):
        cached = self._open_buckets.get(b)
        if cached is not None:
            return cached
        meta = self.buckets_meta.get(str(b))
        if not isinstance(meta, dict):
            raise ValueError(f"missing trader sidecar bucket metadata: {b}")
        expected_name = f"bucket_{b:04d}.parquet"
        if meta.get("filename") != expected_name or not isinstance(meta.get("footer_sha256"), str):
            raise ValueError("invalid trader sidecar bucket metadata")
        path = self.dir / expected_name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"missing trader sidecar bucket file: {path}")
        if footer_fingerprint(path) != meta["footer_sha256"]:
            raise ValueError(f"trader sidecar bucket footer mismatch: {path}")
        pf = self._resources.enter_context(pq.ParquetFile(path))
        schema = pf.schema_arrow
        trader_idx = schema.get_field_index(TRADER)
        time_idx = schema.get_field_index(TIME)
        rg_stats = []
        for i in range(pf.num_row_groups):
            g = pf.metadata.row_group(i)
            t_st = g.column(trader_idx).statistics
            ts_st = g.column(time_idx).statistics
            t_min = t_st.min if (t_st is not None and t_st.has_min_max) else None
            t_max = t_st.max if (t_st is not None and t_st.has_min_max) else None
            ts_min = ts_st.min_raw if (ts_st is not None and ts_st.has_min_max and ts_st.null_count == 0) else None
            rg_stats.append((t_min, t_max, ts_min))
        entry = (pf, rg_stats)
        self._open_buckets[b] = entry
        return entry

    def read_trader_columns(self, trader_address: str, cutoff_ticks: int, timestamp_type,
                            columns: list[str], target_schema: pa.Schema) -> pa.Table:
        if cutoff_ticks <= _MIN_I64:
            return pa.Table.from_batches([], schema=target_schema)
        b = bucket_id(trader_address, self.bucket_count)
        pf, rg_stats = self._bucket(b)
        scalar = None if cutoff_ticks > _MAX_I64 else pa.scalar(cutoff_ticks, type=timestamp_type)
        read_cols = list(columns) if TRADER in columns else [TRADER, *columns]
        drop_trader = TRADER not in columns
        tables = []
        for rg, (t_min, t_max, ts_min) in enumerate(rg_stats):
            if t_max is not None and t_max < trader_address:
                continue
            if t_min is not None and t_min > trader_address:
                break
            if ts_min is not None and ts_min >= cutoff_ticks:
                continue
            tab = pf.read_row_group(rg, columns=read_cols, use_threads=False)
            mask = pc.equal(tab[TRADER], trader_address)
            if scalar is not None:
                mask = pc.and_(mask, pc.less(tab[TIME], scalar))
            tab = tab.filter(pc.fill_null(mask, False))
            if len(tab):
                if drop_trader:
                    tab = tab.select(columns)
                tables.append(tab.cast(target_schema))
        if not tables:
            return pa.Table.from_batches([], schema=target_schema)
        return pa.concat_tables(tables)


class CanonicalHistoryReader:
    def __init__(self, parquet, index_dir=None):
        if sys.byteorder != 'little':
            raise ValueError('little-endian required')
        d = input_path(index_dir if index_dir is not None else Path(parquet).parent)
        parquet = input_path(parquet)
        self.resources = ExitStack()
        self.parquet = parquet
        self._projected_pf = None
        self._trader_sidecar = None
        try:
            self.pf = self.resources.enter_context(pq.ParquetFile(parquet))
            self.schema = self.pf.schema_arrow
            self.timestamp_type = self.schema.field(TIME).type
            fp_hex = footer_fingerprint(parquet)
            fp = bytes.fromhex(fp_hex)
            self.post = {}
            for k in ('coin', 'trader'):
                obj = Postings(d / (k + '.index'), self.pf.metadata.num_rows, fp)
                self.resources.callback(obj.close)
                self.post[k] = obj
            self.starts = [0]
            self.min_ts = []
            self.max_ts = []
            self.min_blocks = []
            self.max_blocks = []
            time_idx = self.schema.get_field_index(TIME)
            block_idx = self.schema.get_field_index(BLOCK)
            for i in range(self.pf.num_row_groups):
                g = self.pf.metadata.row_group(i)
                self.starts.append(self.starts[-1] + g.num_rows)
                t = g.column(time_idx).statistics
                if t is None or not t.has_min_max or t.null_count != 0:
                    raise ValueError('time statistics missing')
                self.min_ts.append(t.min_raw)
                self.max_ts.append(t.max_raw if type(t.max_raw) is int else None)
                b = g.column(block_idx).statistics
                if b is not None and b.has_min_max and b.null_count == 0:
                    self.min_blocks.append(b.min)
                    self.max_blocks.append(b.max if type(b.max) is int else None)
                else:
                    self.min_blocks.append(b.min if (b is not None and b.has_min_max) else None)
                    self.max_blocks.append(None)
            if self.min_ts != sorted(self.min_ts):
                raise ValueError('canonical time order missing')
            sidecar_dir = d / _TRADER_SIDECAR_DIR
            if (sidecar_dir / "manifest.json").is_file():
                try:
                    self._trader_sidecar = _TraderSidecar(
                        sidecar_dir, fp_hex, self.pf.metadata.num_rows, self.resources
                    )
                except (OSError, ValueError):
                    # Stale or mismatched sidecar is never trusted; fall back to canonical index.
                    self._trader_sidecar = None
        except BaseException:
            self.close()
            raise

    def close(self):
        self.resources.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _read(self, kind, key, cutoff, mode, columns=None, *, max_block=None):
        _validate_address(key)
        col = TIME if mode == 'time' else BLOCK
        if mode == 'time':
            c = _cutoff_ticks(cutoff, self.timestamp_type.unit)
            max_row = self.starts[bisect_left(self.min_ts, c)]
            scalar = None if c > _MAX_I64 or c <= _MIN_I64 else pa.scalar(c, type=self.timestamp_type)
        else:
            scalar = HistoryReader._block_cutoff(self, cutoff)
            c = int(cutoff)
            max_row = self.starts[-1]

        target = None
        if columns is not None:
            target = pa.schema([self.schema.field(k) for k in columns], metadata=self.schema.metadata)

        groups = []
        for rg, loc in self.post[kind].groups(key, self.starts, max_row):
            if mode == 'block' and self.min_blocks[rg] is not None and self.min_blocks[rg] >= c:
                continue
            if (max_block is not None and self.max_blocks[rg] is not None
                    and self.min_blocks[rg] is not None and self.min_blocks[rg] > max_block):
                continue
            groups.append((rg, loc))

        if not groups:
            return pa.Table.from_batches([], schema=self.schema if target is None else target)

        n_workers = min(4, max(1, pa.cpu_count()))
        if len(groups) >= 16 and n_workers > 1:
            read_dict = ['input_token_address', 'output_token_address'] if columns is not None else None
            # Partition into contiguous slices to preserve exact canonical group order.
            step = (len(groups) + n_workers - 1) // n_workers
            slices = [groups[i:i + step] for i in range(0, len(groups), step)]

            def _read_slice(chunk):
                out = []
                with pq.ParquetFile(self.parquet, read_dictionary=read_dict) as worker_pf:
                    for rg, loc in chunk:
                        tab = worker_pf.read_row_group(rg, columns=columns, use_threads=False).take(loc)
                        if target is not None:
                            tab = tab.cast(target)
                        if scalar is not None:
                            tab = tab.filter(pc.less(tab[col], scalar))
                        if len(tab):
                            out.append(tab)
                return out

            with ThreadPoolExecutor(max_workers=len(slices)) as ex:
                tables = [tab for part in ex.map(_read_slice, slices) for tab in part]
        else:
            pf = self.pf
            if columns is not None:
                # Decode string dictionaries only after taking the indexed rows.
                # Full history/page reads retain their original schema and path.
                if self._projected_pf is None:
                    self._projected_pf = self.resources.enter_context(pq.ParquetFile(
                        self.parquet, read_dictionary=['input_token_address', 'output_token_address']))
                pf = self._projected_pf
            tables = []
            for rg, loc in groups:
                tab = pf.read_row_group(rg, columns=columns, use_threads=False).take(loc)
                if target is not None:
                    tab = tab.cast(target)
                if scalar is not None:
                    tab = tab.filter(pc.less(tab[col], scalar))
                if len(tab):
                    tables.append(tab)

        if not tables:
            return pa.Table.from_batches([], schema=self.schema if target is None else target)
        ans = pa.concat_tables(tables)
        return ans if mode == 'time' else ans.sort_by(SORT_BLOCK_HISTORY)

    def _paged_history(self, kind, address, before, *, before_block=None, offset=0, limit=100, order="asc"):
        """Count exact matches, materializing full columns only for the requested page."""
        if type(offset) is not int or offset < 0 or type(limit) is not int or limit < 1:
            raise ValueError('invalid history pagination')
        if order not in ("asc", "desc"):
            raise ValueError("order must be 'asc' or 'desc'")
        _validate_address(address)
        tick = _cutoff_ticks(before, self.timestamp_type.unit)
        if tick <= _MIN_I64:
            return pa.Table.from_batches([], schema=self.schema), 0
        last_row = self.starts[bisect_left(self.min_ts, tick)]
        stamp = None if tick > _MAX_I64 else pa.scalar(tick, type=self.timestamp_type)
        block = None if before_block is None else HistoryReader._block_cutoff(self, before_block)

        if order == "asc":
            count, pages = 0, []
            for rg, loc in self.post[kind].groups(address, self.starts, last_row):
                max_t = self.max_ts[rg]
                max_b = self.max_blocks[rg]
                all_before = (
                    max_t is not None and max_t < tick
                    and (block is None or (max_b is not None and max_b < before_block))
                )
                if all_before:
                    valid = loc
                else:
                    projected = self.pf.read_row_group(rg, columns=[TIME, BLOCK], use_threads=False).take(loc)
                    mask = pa.array([True] * len(loc)) if stamp is None else pc.less(projected[TIME], stamp)
                    if block is not None:
                        mask = pc.and_(mask, pc.less(projected[BLOCK], block))
                    valid = loc.filter(pc.fill_null(mask, False))
                end = count + len(valid)
                low, high = max(offset, count), min(offset + limit, end)
                if low < high:
                    selected = valid.slice(low - count, high - low)
                    pages.append(self.pf.read_row_group(rg, use_threads=False).take(selected))
                count = end
            page = pa.concat_tables(pages) if pages else pa.Table.from_batches([], schema=self.schema)
            return page, count

        # order == "desc": compute exact valid locations first (metadata-only for interior RGs),
        # then materialize only the slice [count - offset - limit, count - offset) and reverse it.
        valid_groups = []
        count = 0
        for rg, loc in self.post[kind].groups(address, self.starts, last_row):
            max_t = self.max_ts[rg]
            max_b = self.max_blocks[rg]
            all_before = (
                max_t is not None and max_t < tick
                and (block is None or (max_b is not None and max_b < before_block))
            )
            if all_before:
                valid = loc
            else:
                projected = self.pf.read_row_group(rg, columns=[TIME, BLOCK], use_threads=False).take(loc)
                mask = pa.array([True] * len(loc)) if stamp is None else pc.less(projected[TIME], stamp)
                if block is not None:
                    mask = pc.and_(mask, pc.less(projected[BLOCK], block))
                valid = loc.filter(pc.fill_null(mask, False))
            n_valid = len(valid)
            if n_valid:
                valid_groups.append((rg, valid, count, count + n_valid))
                count += n_valid

        if offset >= count:
            return pa.Table.from_batches([], schema=self.schema), count
        target_hi = count - offset
        target_lo = max(0, target_hi - limit)
        pages = []
        for rg, valid, g_lo, g_hi in valid_groups:
            low, high = max(target_lo, g_lo), min(target_hi, g_hi)
            if low < high:
                selected = valid.slice(low - g_lo, high - low)
                pages.append(self.pf.read_row_group(rg, use_threads=False).take(selected))
        if not pages:
            return pa.Table.from_batches([], schema=self.schema), count
        page = pa.concat_tables(pages)
        rev = pa.array(range(len(page) - 1, -1, -1), type=pa.int64())
        return page.take(rev), count

    def history_page(self, trader_address, before, *, before_block=None, offset=0, limit=100, order="asc"):
        """Count exact wallet matches, materializing full columns only for this page."""
        return self._paged_history('trader', trader_address, before,
                                   before_block=before_block, offset=offset, limit=limit, order=order)

    def coin_history_page(self, token_address, before, *, before_block=None, offset=0, limit=100, order="asc"):
        """Count exact token matches, materializing full columns only for this page."""
        return self._paged_history('coin', token_address, before,
                                   before_block=before_block, offset=offset, limit=limit, order=order)

    def latest_coin_match_with_quote(self, key, quote, before, before_block, columns, qualifies):
        return self.latest_coin_match(key, before, before_block, columns, qualifies, quote=quote)

    def latest_coin_match(self, key, before, before_block, columns, qualifies, *, quote=None):
        """Find the latest qualifying projected row without reading older history."""
        _validate_address(key)
        tick = _cutoff_ticks(before, self.timestamp_type.unit)
        if tick <= _MIN_I64:
            return None
        last_row = self.starts[bisect_left(self.min_ts, tick)]
        stamp = None if tick > _MAX_I64 else pa.scalar(tick, type=self.timestamp_type)
        block = None if before_block is None else HistoryReader._block_cutoff(self, before_block)
        groups = list(self.post['coin'].groups(key, self.starts, last_row))
        newest = None
        rank = None
        for i in range(len(groups) - 1, -1, -1):
            rg, loc = groups[i]
            if block is not None and self.min_blocks[rg] is not None and self.min_blocks[rg] >= before_block:
                continue
            if quote is not None:
                # Pair filtering needs only the two dictionary-encoded addresses.
                # Cold wallets may have years of unrelated quote pairs to skip.
                if self._projected_pf is None:
                    self._projected_pf = self.resources.enter_context(pq.ParquetFile(
                        self.parquet, read_dictionary=['input_token_address', 'output_token_address']))
                pairs = self._projected_pf.read_row_group(
                    rg, columns=['input_token_address', 'output_token_address'], use_threads=False
                ).take(loc)
                src, dst = pairs['input_token_address'], pairs['output_token_address']
                match = pc.or_(pc.and_(pc.equal(src, quote), pc.equal(dst, key)),
                               pc.and_(pc.equal(src, key), pc.equal(dst, quote)))
                loc = loc.filter(pc.fill_null(match, False))
                if not len(loc):
                    continue
            tab = self.pf.read_row_group(rg, columns=columns, use_threads=False).take(loc)
            if stamp is not None:
                tab = tab.filter(pc.less(tab[TIME], stamp))
            if block is not None:
                tab = tab.filter(pc.less(tab[BLOCK], block))
            # Preserve full-history tie-breaking, even across row-group boundaries.
            tab = tab.sort_by([(k, 'descending') for k in (TIME, BLOCK, IDENTITY)])
            for batch in tab.to_batches(max_chunksize=256):
                for row in batch.to_pylist():
                    if qualifies(row):
                        fields = (row[TIME], row[BLOCK], row[IDENTITY])
                        row_rank = tuple((v is not None, v) for v in fields)
                        if rank is None or row_rank > rank:
                            newest, rank = row, row_rank
                        break
                else:
                    continue
                break
            if newest is not None:
                # A prior group with max timestamp == winner can win on a tie.
                prior = groups[i - 1][0] if i else None
                if prior is None:
                    break
                max_ts = self.pf.metadata.row_group(prior).column(self.schema.get_field_index(TIME)).statistics.max
                if max_ts < newest[TIME]:
                    break
        return newest

    def has_coin_trade_after_block(self, token_address, after_block, before, *, before_block=None, min_time=None):
        """Return True iff a strictly prior token swap exists with block_id > after_block (and time >= min_time)."""
        _validate_address(token_address)
        tick = _cutoff_ticks(before, self.timestamp_type.unit)
        if tick <= _MIN_I64:
            return False
        last_row = self.starts[bisect_left(self.min_ts, tick)]
        stamp = None if tick > _MAX_I64 else pa.scalar(tick, type=self.timestamp_type)
        block_cut = None if before_block is None else HistoryReader._block_cutoff(self, before_block)
        min_time_scalar = None if min_time is None else pa.scalar(min_time, type=self.timestamp_type)
        groups = list(self.post['coin'].groups(token_address, self.starts, last_row))
        for rg, loc in reversed(groups):
            if block_cut is not None and self.min_blocks[rg] is not None and self.min_blocks[rg] >= before_block:
                continue
            if self.max_blocks[rg] is not None and self.max_blocks[rg] <= after_block:
                # Timestamp ordering does not imply monotonic block maxima.
                continue
            tab = self.pf.read_row_group(rg, columns=[TIME, BLOCK], use_threads=False).take(loc)
            mask = pc.greater(tab[BLOCK], pa.scalar(after_block, type=pa.int64()))
            if stamp is not None:
                mask = pc.and_(mask, pc.less(tab[TIME], stamp))
            if block_cut is not None:
                mask = pc.and_(mask, pc.less(tab[BLOCK], block_cut))
            if min_time_scalar is not None:
                mask = pc.and_(mask, pc.greater_equal(tab[TIME], min_time_scalar))
            if pc.any(pc.fill_null(mask, False)).as_py():
                return True
        return False

    def read_trading_history_columns(self, token_address, t, columns, *, max_block=None):
        if TIME not in columns or BLOCK not in columns:
            raise ValueError('projected token history needs time and block')
        return self._read('coin', token_address, t, 'time', columns=columns, max_block=max_block)

    def get_history_of_trader_columns(self, trader_address, t, columns):
        if TIME not in columns or BLOCK not in columns:
            raise ValueError('projected wallet history needs time and block')
        if (self._trader_sidecar is not None
                and set(columns).issubset(self._trader_sidecar.columns)):
            _validate_address(trader_address)
            c = _cutoff_ticks(t, self.timestamp_type.unit)
            target = pa.schema([self.schema.field(k) for k in columns], metadata=self.schema.metadata)
            try:
                return self._trader_sidecar.read_trader_columns(
                    trader_address, c, self.timestamp_type, list(columns), target
                )
            except (OSError, ValueError, pa.ArrowNotImplementedError):
                # Only the optional accelerator failed; canonical errors still propagate.
                self._trader_sidecar = None
        return self._read('trader', trader_address, t, 'time', columns=columns)

    def read_trading_history(self, token_address, t):
        return self._read('coin', token_address, t, 'time')

    def get_history_of_trader(self, trader_address, t):
        return self._read('trader', trader_address, t, 'time')

    def read_trading_history_before_block(self, token_address, before_block):
        return self._read('coin', token_address, before_block, 'block')

    def get_history_of_trader_before_block(self, trader_address, before_block):
        return self._read('trader', trader_address, before_block, 'block')
