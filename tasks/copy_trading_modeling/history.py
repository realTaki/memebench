"""Point-in-time, cursor-paged Modeling history, backed by the mounted release.

The cut is evaluator-owned. Pages have no cumulative row or call limit. Large
queries write Arrow batches directly to request-local read-only Parquet artifacts;
no pre-cut copy of the full data is built and no evaluator sample bank is exposed.
"""
from __future__ import annotations

from bisect import bisect_left
from datetime import datetime, timezone
from hashlib import sha256
from heapq import merge
from itertools import islice
import json
from pathlib import Path
from uuid import uuid4
import re

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

# Reuse the existing *storage* format and immutable row-postings implementation,
# not the ZeroShot task's participant tools, role bindings, or prompts.
from tasks.copy_trading_zeroshot.mcp._data._history_layout import footer_fingerprint
from tasks.copy_trading_zeroshot.mcp._data._time_history import Postings

# Safe recorded event columns only. Final snapshot dependent sample membership,
# reply engagement totals / retrospective bot classifications are not history.
SPECS = {
    "trading": ("block_timestamp", "block_id",
                ("dex", "block_id", "block_timestamp", "tx_id", "log_index", "trader_address",
                 "input_token_address", "input_amount", "input_amount_usd",
                 "output_token_address", "output_amount", "output_amount_usd", "ez_swaps_id"),
                ("input_token_address", "output_token_address"), ("trader_address",)),
    "transfers": ("block_timestamp", "block_id",
                  ("token_address", "block_id", "block_timestamp", "tx_id", "transfer_index",
                   "from_address", "to_address", "token_amount_reported", "transfer_id"),
                  ("token_address",), ("from_address", "to_address")),
    "launches": ("launch_timestamp", "launch_block_id",
                 ("token_address", "launch_timestamp", "launch_block_id", "launch_tx_id",
                  "creator_address", "pumpfun_pool_address", "graduated_time", "graduation_block_id",
                  "graduation_tx_id", "graduation_sol_amount_raw", "graduation_token_amount_raw"),
                 ("token_address",), ("creator_address",)),
    "replies": ("reply_timestamp", None,
                ("reply_id", "token_address", "user_address", "reply_timestamp", "text"),
                ("token_address",), ("user_address",)),
    "tokens": ("fetched_timestamp", None,
               ("token_address", "name", "symbol", "uri", "description", "twitter", "telegram",
                "website", "created_timestamp", "metadata_source", "fetch_status",
                "fetched_timestamp", "update_authority", "is_mutable", "name_possibly_changed",
                "identity_source", "identity_launch_tx_id", "identity_same_slot_later_tx_ids"),
               ("token_address",), ("update_authority",)),
}
GRADUATION = ("graduated_time", "graduation_block_id", "graduation_tx_id",
              "graduation_sol_amount_raw", "graduation_token_amount_raw")
PROVENANCE = "recorded_event_or_snapshot_time_only"
PAGINATION_POLICY = "asof-time-ordered-keyset-v1"

class HistoryCursorError(ValueError):
    """The continuation is not valid for the current query and issued frontier."""



def _utc(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("expected timezone-aware ISO timestamp")
    return value.astimezone(timezone.utc)


def _scalar(value, dtype):
    # Compare exactly in ns when the requested boundary falls between source ticks;
    # converting a finer cutoff directly to ms would incorrectly exclude prior rows.
    return pa.scalar(value, type=pa.timestamp("us", tz="UTC"))


def _before(values, value):
    return pc.less(values, _scalar(value, values.type))


def _address_mask(rows, names, value):
    result = None
    for name in names:
        part = pc.fill_null(pc.equal(rows[name], pa.scalar(value, type=rows[name].type)), False)
        result = part if result is None else pc.or_(result, part)
    if result is None:
        raise ValueError("address filter unavailable for this table")
    return result


class CutoffHistory:
    """Trusted history provider. A single instance belongs to one Modeling trial."""

    def __init__(self, root, cutoff, before_block=None):
        root = Path(root).resolve()
        self.root = root / "datasets" if (root / "datasets").is_dir() else root
        self.cutoff = self.fit_cutoff = _utc(cutoff)
        if before_block is not None and (type(before_block) is not int or before_block < 0):
            raise ValueError("invalid cutoff block")
        self.before_block = before_block
        self._files = {}
        self._postings = {}
        self._starts = {}
        self._ordered_groups = {}
        self._frontier_generation = 0
        self._identity = None

    def advance_bound(self, cutoff, before_block):
        """Advance the trusted live visibility boundary, retaining readers and indexes."""
        cutoff = _utc(cutoff)
        if type(before_block) is not int or before_block < 0:
            raise ValueError("invalid live signal block")
        if cutoff < self.cutoff or (cutoff == self.cutoff and self.before_block is not None
                                    and before_block < self.before_block):
            raise ValueError("live history boundary cannot move backwards")
        self.cutoff, self.before_block = cutoff, before_block
        self._frontier_generation += 1

    def close(self):
        for p in self._postings.values():
            p.close()
        for f in self._files.values():
            f.close()
        self._postings.clear()
        self._files.clear()
        self._starts.clear()
        self._ordered_groups.clear()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _file(self, table):
        if table not in SPECS:
            raise ValueError("unknown history table")
        if table not in self._files:
            self._files[table] = pq.ParquetFile(self.root / table / (table + ".parquet"))
        return self._files[table]

    def _identity_available(self):
        schema = self._file("tokens").schema_arrow
        columns = ("token_address", "identity_source", "identity_launch_tx_id", "name", "symbol")
        return all(c in schema.names and (pa.types.is_string(schema.field(c).type)
                                         or pa.types.is_large_string(schema.field(c).type))
                   for c in columns)

    def _launch_identity(self):
        # A later metadata fetch is NOT an as-of snapshot. Only the independently
        # attested issuance name/symbol (exact launch transaction match) is usable.
        if self._identity is None:
            fields = ["token_address", "identity_source", "identity_launch_tx_id", "name", "symbol"]
            rows = self._file("tokens").read(columns=fields, use_threads=False)
            mask = pc.fill_null(pc.equal(rows["identity_source"], "launch_tx"), False)
            identities = {}
            for row in rows.filter(mask).to_pylist():
                key = (row["token_address"], row["identity_launch_tx_id"])
                if not all(isinstance(x, str) and x for x in key):
                    continue
                # Multiple competing records are ambiguous; expose nothing.
                identities[key] = (row["name"], row["symbol"]) if key not in identities else (None, None)
            self._identity = identities
        return self._identity

    def _output_schema(self, table, f):
        fields = [f.schema_arrow.field(c) for c in SPECS[table][2] if c in f.schema_arrow.names]
        if table == "launches" and self._identity_available() and {"token_address", "launch_tx_id"}.issubset(f.schema_arrow.names):
            fields.extend((pa.field("launch_name", pa.string()), pa.field("launch_symbol", pa.string())))
        return pa.schema(fields)

    def bounds(self):
        return {"cutoff": self.fit_cutoff.isoformat(), "history_cutoff": self.cutoff.isoformat(),
                "history_before_block": self.before_block}

    def tables(self):
        # No total row counts, actual max timestamps or future dataset values.
        entries = []
        for name, (stamp, block, columns, token, wallet) in SPECS.items():
            f = self._file(name)
            if stamp not in f.schema_arrow.names:
                raise ValueError("missing event/snapshot timestamp")
            entries.append({"table": name, "time_column": stamp,
                            "columns": [{"name": field.name, "type": str(field.type)}
                                        for field in self._output_schema(name, f)],
                            "token_address_filter": any(c in f.schema_arrow.names for c in token),
                            "wallet_address_filter": any(c in f.schema_arrow.names for c in wallet)})
        return {**self.bounds(), "tables": entries, "provenance": PROVENANCE,
                "pagination": {"order": ["desc", "asc"], "default": "desc", "count": "all matching as-of rows",
                               "rows": "returned page rows", "cursor": "same query and issued history frontier"},
                "notes": [
                    "All rows have their recorded event/snapshot timestamp strictly before history_cutoff.",
                    "Graduation values are masked unless the graduation itself occurred before the current history boundary.",
                    "Tokens are dated snapshots; a later metadata snapshot is unavailable, even if the token was launched earlier.",
                    "Launch name/symbol are available only when the dataset attests the exact preceding launch transaction as their identity source.",
                    "Replies contain recorded comments, not retrospective popularity/bot labels.",
                    "Final evaluator examples/outcomes are excluded: even inclusion in that sample bank depends on later observability.",
                    "USD values are recorded trade observations, not a claim of historical publication-time availability.",
                ]}

    def _posting_groups(self, f, token, wallet, high):
        # Existing exact coin/trader row postings provide sparse access without
        # rebuilding the 60 GB source or scanning every row group on each query.
        kind, address = ("trader", wallet) if wallet is not None else ("coin", token)
        path = self.root / "trading" / (kind + ".index")
        if address is None or not path.is_file():
            return ((g, None) for g in range(f.num_row_groups))
        if kind not in self._postings:
            fingerprint = bytes.fromhex(footer_fingerprint(self.root / "trading/trading.parquet"))
            self._postings[kind] = Postings(path, f.metadata.num_rows, fingerprint)
        if "trading" not in self._starts:
            starts, minima = [0], []
            stamp_i = f.schema.names.index("block_timestamp")
            for i in range(f.num_row_groups):
                group = f.metadata.row_group(i)
                starts.append(starts[-1] + group.num_rows)
                stats = group.column(stamp_i).statistics
                minima.append(_utc(stats.min) if stats is not None and stats.has_min_max else None)
            ordered = all(t is not None for t in minima) and minima == sorted(minima)
            self._starts["trading"] = starts, minima if ordered else None
        starts, minima = self._starts["trading"]
        max_row = starts[bisect_left(minima, high)] if minima is not None else starts[-1]
        return self._postings[kind].groups(address, starts, max_row)

    def _plan(self, table, limit, columns, wallet_address, token_address, start, stop):
        f = self._file(table)
        stamp, block, approved, token_cols, wallet_cols = SPECS[table]
        schema = f.schema_arrow
        public_schema = self._output_schema(table, f)
        approved = public_schema.names
        selected = list(approved if columns is None else columns)
        if (not selected or len(set(selected)) != len(selected)
                or any(c not in approved for c in selected)):
            raise ValueError("invalid or unavailable history columns")
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive page size")
        low = _utc(start) if start is not None else None
        high = min(self.cutoff, _utc(stop)) if stop is not None else self.cutoff
        if low is not None and low >= high:
            raise ValueError("history time range must be before cutoff")
        if stamp not in schema.names or not pa.types.is_timestamp(schema.field(stamp).type):
            raise ValueError("missing history timestamp")
        if not schema.field(stamp).type.tz:
            raise ValueError("history timestamp must have timezone")
        needed = [*(c for c in selected if c in schema.names), stamp]
        if table == "launches" and any(c in selected for c in ("launch_name", "launch_symbol")):
            needed.extend(("token_address", "launch_tx_id"))
        for addr, fields in ((token_address, token_cols), (wallet_address, wallet_cols)):
            if addr is not None:
                if not isinstance(addr, str) or not addr:
                    raise ValueError("address filter must be a nonempty string")
                available = [c for c in fields if c in schema.names]
                if not available:
                    raise ValueError("address filter unavailable for this table")
                needed.extend(available)
        if self.before_block is not None and block is not None:
            if block not in schema.names:
                raise ValueError("missing block cutoff key")
            needed.append(block)
        if table == "launches" and any(c in selected for c in GRADUATION):
            needed.extend(c for c in ("graduated_time", "graduation_block_id") if c in schema.names)
        needed = list(dict.fromkeys(needed))
        out_schema = pa.schema([public_schema.field(c) for c in selected])
        return f, stamp, block, selected, needed, out_schema, low, high

    def _group_time_ordered(self, table, f, stamp):
        """Row-group order is usable only for nonoverlapping timestamp ranges."""
        if table not in self._ordered_groups:
            stats = [f.metadata.row_group(g).column(f.schema.names.index(stamp)).statistics
                     for g in range(f.num_row_groups)]
            self._ordered_groups[table] = (all(x is not None and x.has_min_max for x in stats)
                and all(a.max <= b.min for a,b in zip(stats,stats[1:])))
        return self._ordered_groups[table]

    def _locations(self, f, g, indexed, stamp, block, low, high, token, wallet, token_cols, wallet_cols):
        """Exact filtered locations; trusted postings and interior RG stats avoid payload reads."""
        meta = f.metadata.row_group(g)
        ts = meta.column(f.schema.names.index(stamp)).statistics
        if ts is not None and ts.has_min_max:
            if _utc(ts.min) >= high or (low is not None and _utc(ts.max) < low):
                return range(0)
        time_all = (ts is not None and ts.has_min_max and ts.null_count == 0
                    and _utc(ts.max) < high and (low is None or _utc(ts.min) >= low))
        block_all = self.before_block is None or block is None
        if not block_all:
            st = meta.column(f.schema.names.index(block)).statistics
            if st is not None and st.has_min_max and st.min >= self.before_block:
                return range(0)
            block_all = st is not None and st.has_min_max and st.null_count == 0 and st.max < self.before_block
        # A canonical posting is exactly one address filter. Other filters still
        # require projected source columns, including intersected coin+wallet.
        filters = []
        if token is not None and (indexed is None or wallet is not None):
            filters.append((token,token_cols))
        if wallet is not None and indexed is None:
            filters.append((wallet,wallet_cols))
        if time_all and block_all and not filters:
            return indexed if indexed is not None else range(meta.num_rows)
        cols = ([] if time_all else [stamp]) + ([] if block_all else [block])
        cols += [c for _,names in filters for c in names]
        rows = f.read_row_group(g,columns=list(dict.fromkeys(cols)),use_threads=False)
        if indexed is not None:
            rows = rows.take(indexed)
        mask = pa.array([True]*len(rows),type=pa.bool_())
        if not time_all:
            mask = pc.and_(mask,pc.fill_null(_before(rows[stamp],high),False))
            if low is not None:
                mask = pc.and_(mask,pc.fill_null(pc.greater_equal(rows[stamp],_scalar(low,rows[stamp].type)),False))
        if not block_all:
            mask = pc.and_(mask,pc.fill_null(pc.less(rows[block],pa.scalar(self.before_block,type=rows[block].type)),False))
        for address,names in filters:
            mask = pc.and_(mask,_address_mask(rows,names,address))
        locations = pc.indices_nonzero(mask)
        return indexed.take(locations) if indexed is not None else locations

    def _ranked(self, f, g, valid, stamp, order, after, limit):
        """Get only the first requested order keys within this RG, without payload columns."""
        loc = valid if isinstance(valid,pa.Array) else pa.array(valid,type=pa.uint32())
        ticks = f.read_row_group(g,columns=[stamp],use_threads=False)[stamp].take(loc).cast(pa.int64())
        if after is not None:
            tick,rg,row = after
            desc = order == "desc"
            compare = pc.less if desc else pc.greater
            mask = compare(ticks,pa.scalar(tick,type=pa.int64()))
            tie = pc.equal(ticks,pa.scalar(tick,type=pa.int64()))
            if g == rg:
                tie = pc.and_(tie,compare(loc,pa.scalar(row,type=loc.type)))
            elif (g < rg if desc else g > rg):
                pass
            else:
                tie = pa.array([False]*len(loc),type=pa.bool_())
            mask = pc.or_(mask,tie)
            loc,ticks = pc.filter(loc,mask),pc.filter(ticks,mask)
        if not len(loc):
            return []
        keys = pa.table({"tick":ticks,"row":loc})
        direction = "descending" if order == "desc" else "ascending"
        idx = pc.sort_indices(keys,sort_keys=[("tick",direction),("row",direction)]).slice(0,limit)
        return [(x["tick"],g,x["row"]) for x in keys.take(idx).to_pylist()]

    def _payload(self, f, g, offsets, needed, selected, table, out_schema):
        page = f.read_row_group(g,columns=needed,use_threads=False).take(pa.array(offsets,type=pa.uint32()))
        # A visible launch can only expose graduation already observed at this boundary.
        if table == "launches" and any(c in selected for c in GRADUATION):
            if "graduated_time" not in page.column_names:
                observed = pa.array([False]*len(page),type=pa.bool_())
            else:
                observed = pc.fill_null(_before(page["graduated_time"],self.cutoff),False)
            if self.before_block is not None:
                if "graduation_block_id" not in page.column_names:
                    observed = pa.array([False]*len(page),type=pa.bool_())
                else:
                    b = page["graduation_block_id"]
                    observed = pc.and_(observed,pc.fill_null(pc.less(b,pa.scalar(self.before_block,type=b.type)),False))
            for field in GRADUATION:
                if field in page.column_names:
                    i = page.schema.get_field_index(field)
                    page = page.set_column(i,field,pc.if_else(observed,page[field],None))
        if table == "launches" and any(c in selected for c in ("launch_name","launch_symbol")):
            identities = self._launch_identity()
            pairs = [identities.get((token,tx),(None,None)) for token,tx in
                     zip(page["token_address"].to_pylist(),page["launch_tx_id"].to_pylist())]
            for i,field in enumerate(("launch_name","launch_symbol")):
                if field in selected:
                    page = page.append_column(field,pa.array([pair[i] for pair in pairs],type=pa.string()))
        return page.select(selected).cast(out_schema)

    def _pages(self, table, *, cursor=None, limit=1000, columns=None, order="desc",
               wallet_address=None, token_address=None, start=None, stop=None):
        f,stamp,block,selected,needed,out_schema,low,high = self._plan(
            table,limit,columns,wallet_address,token_address,start,stop)
        if order not in ("asc","desc"):
            raise ValueError("history order must be asc or desc")
        # Bind continuation to the actual issued history frontier and every filter
        # relevant to ordering; changing page size is harmless.
        signature = sha256(json.dumps([table,selected,wallet_address,token_address,
            low.isoformat() if low else None,high.isoformat(),self.cutoff.isoformat(),
            self.before_block,self._frontier_generation,order],separators=(",",":")).encode()).hexdigest()
        after = None
        if cursor is not None:
            m = re.fullmatch(r"([0-9a-f]{64}):(-?\d+):(\d+):(\d+)",cursor) if isinstance(cursor,str) else None
            if m is None or m.group(1) != signature:
                raise HistoryCursorError("History cursor belongs to a different query or issued signal; start a fresh query.")
            after = tuple(map(int,m.groups()[1:]))
            if after[1]>=f.num_row_groups or after[2]>=f.metadata.row_group(after[1]).num_rows:
                raise HistoryCursorError("Invalid history cursor; start a fresh query.")
        _,_,_,token_cols,wallet_cols = SPECS[table]
        token_cols = [c for c in token_cols if c in needed]
        wallet_cols = [c for c in wallet_cols if c in needed]
        groups = self._posting_groups(f,token_address,wallet_address,high) if table == "trading" else (
            (g,None) for g in range(f.num_row_groups))
        ordered = self._group_time_ordered(table,f,stamp)
        if ordered and order == "desc":
            groups = reversed(list(groups))
        best,total = [],0
        for g,indexed in groups:
            valid = self._locations(f,g,indexed,stamp,block,low,high,token_address,wallet_address,token_cols,wallet_cols)
            total += len(valid)
            if not len(valid):
                continue
            # Nonoverlapping RG timestamps permit metadata-only counting of
            # everything outside the page/Cursor. Unordered files instead
            # merge bounded exact chronological candidates from each group.
            if ordered:
                if len(best)>=limit+1 or (after is not None and (g>after[1] if order=="desc" else g<after[1])):
                    continue
                ranked = self._ranked(f,g,valid,stamp,order,after,limit+1-len(best))
                best.extend(ranked)
            else:
                ranked = self._ranked(f,g,valid,stamp,order,after,limit+1)
                best = list(islice(merge(best,ranked,reverse=order=="desc"),limit+1))
        more = len(best)>limit
        keys = best[:limit]
        next_cursor = signature+":"+":".join(map(str,keys[-1])) if more else None
        dtype = f.schema_arrow.field(stamp).type
        def iso(tick):return pa.scalar(tick,type=dtype).as_py().isoformat()
        state = {"next_cursor":next_cursor,"schema":out_schema,"total_count":total,
                 "order":order,"page_min_timestamp":iso(min(x[0] for x in keys)) if keys else None,
                 "page_max_timestamp":iso(max(x[0] for x in keys)) if keys else None}

        def generate():
            # Only selected page payloads. Batches bound transient memory even
            # when a caller deliberately requests a very large page.
            for start in range(0,len(keys),65536):
                batch = keys[start:start+65536]
                per_group = {}
                for i,(_,g,row) in enumerate(batch):
                    per_group.setdefault(g,[]).append((i,row))
                pages,positions = [],[]
                for g,members in per_group.items():
                    pages.append(self._payload(f,g,[row for _,row in members],needed,selected,table,out_schema))
                    positions.extend(i for i,_ in members)
                page = pa.concat_tables(pages)
                if positions != list(range(len(batch))):
                    page = page.take(pc.sort_indices(pa.array(positions,type=pa.int64())))
                yield page
        return generate(),state

    def query(self, table, **kwargs):
        pages, state = self._pages(table, **kwargs)
        batches = list(pages)
        return (pa.concat_tables(batches) if batches else pa.Table.from_batches([], schema=state["schema"]),
                state["next_cursor"])

    def query_artifact(self, root, table, **kwargs):
        """Write only requested rows as a streamed Arrow/Parquet artifact."""
        root = Path(root)
        pages, state = self._pages(table, **kwargs)
        ident = uuid4().hex
        output = root / (ident + ".parquet")
        temporary = root / ("." + ident + ".tmp")
        count = 0
        try:
            with pq.ParquetWriter(temporary, state["schema"], compression="zstd") as writer:
                for page in pages:
                    writer.write_table(page)
                    count += len(page)
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
        return {"format": "parquet", "path": "/query/" + output.name, "table": table,
                "rows": count, "count": state["total_count"], "columns": state["schema"].names,
                "order": state["order"], "page_min_timestamp": state["page_min_timestamp"],
                "page_max_timestamp": state["page_max_timestamp"], "has_more": state["next_cursor"] is not None,
                "next_cursor": state["next_cursor"], "bytes": output.stat().st_size,
                **self.bounds(), "provenance": PROVENANCE}
