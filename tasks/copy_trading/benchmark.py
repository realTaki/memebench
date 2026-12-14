"""Modern benchmark trusted sampling, evidence cutoff, and scoring."""
from functools import lru_cache
import datetime
from pathlib import Path
from collections import defaultdict
from collections.abc import Mapping
from copy import deepcopy
import bisect, json, random, re
import pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq

from .prediction import BINARY_V1, FOLLOW_V1, OUTCOME3_V2, valid_outcome, valid_prediction, valid_protocol

from .agent._timing import timing_display
from .mcp.chart_diagnostics import MAX_CHART_INTERVAL_SECONDS, MAX_CHART_SLOTS, chart_error
from .mcp._data._history import CUTOFF_TIMESTAMP_PATTERN

PRIOR_COLUMN = 'wallet_prior_tokens'
PAPER_COLUMN = 'is_paper_sample'
TASK_FILENAME = 'copy_trading.parquet'
SAMPLE_COLUMNS = ('sample_id', 'token_address', 'wallet_address', 'first_buy_timestamp',
                  'first_buy_block_id', 'first_trade')
SCORE_COLUMNS = ('sample_id', 'profitable', 'outcome')

_ASC_ORDER_TOOLS = frozenset((
    'token_history', 'wallet_history', 'token_ohlcv', 'token_transfers', 'token_replies',
))
_DESC_ORDER_TOOLS = frozenset((
    'wallet_closed_projects', 'wallet_open_positions',
))
_ORDERABLE_TOOLS = _ASC_ORDER_TOOLS | _DESC_ORDER_TOOLS


class Evaluation:
    def __init__(self, root, history_root=None, *, timing_train_profile=None, labels_path=None):
        root = Path(root)
        merged = root / TASK_FILENAME
        if merged.is_file():
            if labels_path is not None:
                raise ValueError('labels_path is only supported for legacy split releases')
            self.x = self.y = pq.ParquetFile(merged)
            self.groups = [{'row_group': i, 'rows': self.x.metadata.row_group(i).num_rows}
                           for i in range(self.x.num_row_groups)]
            for field, dtype in ((PAPER_COLUMN, pa.bool_()), (PRIOR_COLUMN, pa.uint32()),
                                 ('profitable', pa.bool_()), ('outcome', pa.string()),
                                 ('net_swap_cashflow_usd', pa.float64())):
                if field not in self.x.schema_arrow.names or self.x.schema_arrow.field(field).type != dtype:
                    raise ValueError(f'invalid canonical task field: {field}')
        else:
            self.groups = json.loads((root / 'manifest.json').read_text())
            self.x = pq.ParquetFile(root / 'samples.parquet')
            self.y = pq.ParquetFile(Path(labels_path) if labels_path is not None else root / 'labels.parquet')
        schema = self.x.schema_arrow
        if not set(SAMPLE_COLUMNS).issubset(schema.names):
            raise ValueError('missing decision sample columns')
        self._has_paper_column = PAPER_COLUMN in schema.names
        if self._has_paper_column and schema.field(PAPER_COLUMN).type != pa.bool_():
            raise ValueError('is_paper_sample must be a Boolean column')
        # Positive allowlist: co-located outcomes and future columns cannot enter agent samples.
        self._sample_columns = list(SAMPLE_COLUMNS)
        self.issued = {}
        self.verified = set()
        self.history_root = Path(history_root).resolve() if history_root else None
        if timing_train_profile is not None:
            from .mcp._data.timing_amount_quantity import validate_train_profile
            timing_train_profile = validate_train_profile(timing_train_profile)
        self._timing_train_profile = timing_train_profile
        self._token_swaps_cache = {}
        if not isinstance(self.groups, list) or self.x.num_row_groups != self.y.num_row_groups or self.x.num_row_groups != len(self.groups):
            raise ValueError('sample/label/manifest row-group count mismatch')
        for i, group in enumerate(self.groups):
            if (not isinstance(group, dict) or type(group.get('row_group')) is not int
                    or group['row_group'] != i or type(group.get('rows')) is not int
                    or group['rows'] != self.x.metadata.row_group(i).num_rows
                    or group['rows'] != self.y.metadata.row_group(i).num_rows):
                raise ValueError(f'sample/label/manifest row-group mismatch at {i}')
            if self._has_paper_column:
                if set(group) != {'row_group', 'rows'}:
                    raise ValueError('tagged samples require a manifest with only row_group and rows')
            elif type(group.get('paper')) is not bool:
                raise ValueError('legacy samples require a Boolean paper flag per manifest row group')

    @classmethod
    def from_dataset(cls, data_root, *, timing_train_profile=None, labels_path=None):
        """Open the task payload in the trusted runner, never in the answering agent."""
        from .mcp._data._history_layout import dataset_directory
        return cls(dataset_directory(data_root) / 'tasks' / 'copy_trading', data_root,
                   timing_train_profile=timing_train_profile, labels_path=labels_path)

    def has_context_tools(self):
        if self.history_root is None:
            return False
        from .mcp._data._history_layout import dataset_directory
        data = dataset_directory(self.history_root)
        return all((data / t / f'{t}.parquet').is_file() for t in ('launches', 'replies', 'transfers'))

    def issue_direct(self, row_group, offset, sample_id):
        """Trusted fast path: issue one verified sample directly by (row_group, offset, sample_id)."""
        if (type(row_group) is not int or type(offset) is not int
                or not 0 <= row_group < self.x.num_row_groups
                or not 0 <= offset < self.x.metadata.row_group(row_group).num_rows
                or not isinstance(sample_id, str)
                or not re.fullmatch('[0-9a-f]{32}', sample_id)):
            raise ValueError('invalid direct sample coordinates')
        row = self.x.read_row_group(row_group, columns=self._sample_columns).slice(offset, 1).to_pylist()[0]
        if row['sample_id'].hex() != sample_id:
            raise ValueError('direct sample identity does not match this dataset release')
        row['sample_id'] = sample_id
        row['first_buy_timestamp'] = row['first_buy_timestamp'].isoformat()
        self.issued[sample_id] = (row_group, offset, {**row, 'first_trade': dict(row['first_trade'])})
        return row

    def sample(self, n, *, seed, label=False, scope='all', min_wallet_prior_tokens=16):
        """Sample without replacement; defaults to 16 distinct eligible wallet mints before entry. Pass 0 to disable."""
        if type(n) is not int or not 1 <= n <= 10000 or type(seed) is not int:
            raise ValueError('invalid n/seed')
        if type(label) is not bool:
            raise ValueError('label must be a Boolean')
        if scope not in ('all', 'paper'):
            raise ValueError('invalid scope')
        if type(min_wallet_prior_tokens) is not int or min_wallet_prior_tokens < 0:
            raise ValueError('min_wallet_prior_tokens must be a nonnegative integer')
        filter_paper = scope == 'paper' and self._has_paper_column
        gg = [x for x in self.groups if scope == 'all' or filter_paper or x['paper']]
        c = [0]
        selected = {}
        for g in gg:
            available = g['rows']
            ix = g['row_group']
            mask = self._paper_flags(ix) if filter_paper else None
            if min_wallet_prior_tokens:
                col = self._prior_counts(ix)
                prior = (pc.greater_equal(col, min_wallet_prior_tokens)
                         if min_wallet_prior_tokens <= 2**32 - 1 else None)
                if prior is None:
                    selected[ix] = pa.array([], type=pa.uint64())
                    available = 0
                    c.append(c[-1])
                    continue
                mask = prior if mask is None else pc.and_(mask, prior)
            if mask is not None:
                offsets = pc.indices_nonzero(mask)
                selected[ix] = offsets
                available = len(offsets)
            c.append(c[-1] + available)
        if n > c[-1]:
            raise ValueError('not enough eligible samples')
        wanted = defaultdict(list)
        out = [None] * n
        for q, p in enumerate(random.Random(seed).sample(range(c[-1]), n)):
            ix = bisect.bisect_right(c, p) - 1
            g = gg[ix]['row_group']
            o = p - c[ix]
            if g in selected:
                o = selected[g][o].as_py()
            wanted[g].append((q, o))
        for g, rows in wanted.items():
            offsets = [o for _, o in rows]
            vals = self.x.read_row_group(g, columns=self._sample_columns).take(offsets).to_pylist()
            ys = self._labels(g).take(offsets).to_pylist() if label else None
            for i, ((q, o), d) in enumerate(zip(rows, vals)):
                d['sample_id'] = d['sample_id'].hex()
                d['first_buy_timestamp'] = d['first_buy_timestamp'].isoformat()
                self.issued[d['sample_id']] = (g, o, {**d, 'first_trade': dict(d['first_trade'])})
                if ys is not None:
                    y = ys[i]
                    if y['sample_id'].hex() != d['sample_id'] or type(y['profitable']) is not bool:
                        raise ValueError('sample/label alignment mismatch')
                    d['label'] = y['profitable']
                out[q] = d
        assert len({x['sample_id'] for x in out}) == n
        return out

    def verify(self, id, prediction, *, prediction_protocol=BINARY_V1):
        """Score exactly one submission for an issued sample; trusted evaluator only."""
        if (not valid_protocol(prediction_protocol) or not valid_prediction(prediction_protocol, prediction)
                or type(id) is not str or id not in self.issued or id in self.verified):
            raise ValueError('invalid, unissued or already submitted prediction')
        g, o, _ = self.issued[id]
        v = self._labels(g).slice(o, 1).to_pylist()[0]
        if (v['sample_id'].hex() != id or type(v['profitable']) is not bool
                or not valid_outcome(v['outcome'])):
            raise ValueError('sample/label alignment or outcome mismatch')
        self.verified.add(id)
        if prediction_protocol == BINARY_V1:
            return {'correct': prediction == v['profitable'], 'real_label': v['profitable']}
        return {'prediction_protocol': prediction_protocol, 'outcome': prediction,
                'correct': prediction == v['outcome'], 'real_label': v['outcome']}

    def verify_report(self, id, report, *, prediction_protocol=BINARY_V1):
        """Verify an agent report against the trusted operator's pinned protocol, not a claimed tag."""
        if (not valid_protocol(prediction_protocol) or not isinstance(report, Mapping)
                or report.get('prediction_protocol', BINARY_V1) != prediction_protocol):
            raise ValueError('missing or mismatched prediction protocol')
        key, other = ('prediction', 'outcome') if prediction_protocol == BINARY_V1 else ('outcome', 'prediction')
        if key not in report or other in report:
            raise ValueError('missing or ambiguous prediction')
        if prediction_protocol == OUTCOME3_V2:
            if report.get('economic_protocol') != FOLLOW_V1 or type(report.get('follow')) is not bool:
                raise ValueError('v2 agent report requires a distinct Boolean follow decision under the pinned economic protocol')
            result = self.verify(id, report[key], prediction_protocol=prediction_protocol)
            return {**result, 'economic_protocol': FOLLOW_V1, 'follow': report['follow']}
        return self.verify(id, report[key], prediction_protocol=prediction_protocol)

    def paper_membership(self, sample_id):
        """Return paper-cohort membership of an issued ID for trusted reporting only."""
        if type(sample_id) is not str or sample_id not in self.issued:
            raise ValueError('unissued sample id')
        g, o, _ = self.issued[sample_id]
        if self._has_paper_column:
            return self._paper_flags(g)[o].as_py()
        return self.groups[g]['paper']

    @lru_cache(maxsize=24)
    def _paper_flags(self, g):
        col = self.x.read_row_group(g, columns=[PAPER_COLUMN])[PAPER_COLUMN]
        if col.null_count:
            raise ValueError('null paper-cohort membership')
        return col

    @lru_cache(maxsize=512)
    def _prior_counts(self, g):
        schema = self.x.schema_arrow
        if (PRIOR_COLUMN not in schema.names or
                schema.field(PRIOR_COLUMN).type != pa.uint32()):
            raise ValueError('Positive min_wallet_prior_tokens requires the wallet_prior_tokens column in the task table')
        col = self.x.read_row_group(g, columns=[PRIOR_COLUMN])[PRIOR_COLUMN]
        if col.null_count:
            raise ValueError('null wallet prior token count')
        return col

    @lru_cache(maxsize=24)
    def _labels(self, g):
        return self.y.read_row_group(g, columns=list(SCORE_COLUMNS))

    @lru_cache(maxsize=1)
    def _reader(self):
        if self.history_root is None:
            raise ValueError("a pinned MEMEBench dataset root is required")
        # Dataset files are input only. Never resolve Python from the data mount.
        from .mcp._data._history import HistoryReader
        return HistoryReader.from_root(self.history_root)

    def _get_cached_token_swaps(self, id):
        cached = self._token_swaps_cache.get(id)
        if cached is not None:
            return cached
        from .mcp._data import token_history
        row = self.issued[id][2]
        stamp = datetime.datetime.fromisoformat(row["first_buy_timestamp"])
        swaps = token_history(self._reader(), row["token_address"], stamp,
                              before_block=row["first_buy_block_id"])
        # Bound cache size so multi-case Python loops stay memory-safe.
        if len(self._token_swaps_cache) >= 4:
            self._token_swaps_cache.clear()
        self._token_swaps_cache[id] = swaps
        return swaps

    def _history(self, id, wallet):
        if not wallet:
            return self._get_cached_token_swaps(id)
        from .mcp._data import wallet_history
        row = self.issued[id][2]
        stamp = datetime.datetime.fromisoformat(row["first_buy_timestamp"])
        return wallet_history(self._reader(), row["wallet_address"], stamp,
                              before_block=row["first_buy_block_id"])

    def _history_page(self, id, offset, limit, *, wallet=True, order="asc"):
        row = self.issued[id][2]
        stamp = datetime.datetime.fromisoformat(row["first_buy_timestamp"])
        # If full token swaps are already cached in RAM, serve pages directly.
        if not wallet and id in self._token_swaps_cache:
            return evidence_page(self._token_swaps_cache[id], offset, limit, reverse=(order == "desc"))
        reader = self._reader()
        paged = getattr(reader, 'history_page' if wallet else 'coin_history_page', None)
        if paged is None:
            return evidence_page(self._history(id, wallet), offset, limit, reverse=(order == "desc"))
        addr = row["wallet_address"] if wallet else row["token_address"]
        rows, count = paged(addr, stamp, before_block=row["first_buy_block_id"],
                            offset=offset, limit=limit, order=order)
        page = evidence_page(rows, 0, limit)
        page['count'] = count
        page['next_offset'] = offset + len(rows) if offset + len(rows) < count else None
        return page

    @lru_cache(maxsize=8)
    def _wallet_settlement(self, id):
        if self.history_root is None:
            raise ValueError("a pinned MEMEBench dataset root is required")
        from .mcp import _data as queries
        row = self.issued[id][2]
        return queries.wallet_settlement(
            self._reader(), self.history_root, row["wallet_address"],
            row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
            exclude_token=row["token_address"],
        )

    @lru_cache(maxsize=8)
    def _cached_launches(self, id, include_graduation_time=False):
        from .mcp import _data as queries
        row = self.issued[id][2]
        return queries.token_launches(
            self.history_root, row["token_address"], row["first_buy_timestamp"],
            before_block=row["first_buy_block_id"],
            include_graduation_time=include_graduation_time,
        )

    @lru_cache(maxsize=8)
    def _cached_transfers(self, id):
        from .mcp import _data as queries
        row = self.issued[id][2]
        return queries.token_transfers(
            self.history_root, row["token_address"], row["first_buy_timestamp"],
            before_block=row["first_buy_block_id"],
        )

    @lru_cache(maxsize=24)
    def _context(self, id, tool, window_minutes=None, interval_seconds=None, window_end=None):
        row = self.issued[id][2]
        if tool == "timing_amount_quantity":
            from .mcp._data import timing_amount_quantity
            return pa.Table.from_pylist([timing_amount_quantity(
                row["first_trade"], train_profile=self._timing_train_profile,
            )])
        if self.history_root is None:
            raise ValueError("a pinned MEMEBench dataset root is required")
        from .mcp import _data as queries

        if tool == "token_launches":
            return self._cached_launches(id, include_graduation_time=False)
        if tool == "token_transfers":
            return self._cached_transfers(id)
        if tool == "token_metadata":
            return queries.token_metadata(
                self.history_root, row["token_address"], row["first_buy_timestamp"],
                before_block=row["first_buy_block_id"],
                trigger_tx=row["first_trade"].get("transaction_id"),
            )
        if tool == "token_early_buy_signals":
            # If full token swaps are already cached, reuse them; otherwise let
            # token_early_buy_signals use its fast 6-block early-stop scan.
            cached_swaps = self._token_swaps_cache.get(id)
            return queries.token_early_buy_signals(
                self.history_root, self._reader(), row["token_address"],
                row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
                swaps=cached_swaps, launches=self._cached_launches(id, include_graduation_time=False),
            )
        if tool == "token_market_summary":
            return queries.token_market_summary(
                self.history_root, self._reader(), row["token_address"],
                row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
                swaps=self._get_cached_token_swaps(id),
                launches=self._cached_launches(id, include_graduation_time=False),
            )
        if tool == "token_ohlcv":
            return queries.token_ohlcv(
                self.history_root, self._reader(), row["token_address"],
                row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
                swaps=self._get_cached_token_swaps(id),
                launches=self._cached_launches(id, include_graduation_time=False),
            )
        if tool == "token_gradual_bundle_evidence":
            return queries.token_gradual_bundle_evidence(
                self.history_root, self._reader(), row["token_address"],
                row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
                swaps=self._get_cached_token_swaps(id),
                launches=self._cached_launches(id, include_graduation_time=False),
                transfers=self._cached_transfers(id),
            )
        if tool == "token_bump_evidence":
            return queries.token_bump_evidence(
                self.history_root, self._reader(), row["token_address"],
                row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
                swaps=self._get_cached_token_swaps(id),
                launches=self._cached_launches(id, include_graduation_time=True),
                transfers=self._cached_transfers(id),
            )
        if tool == "token_candlestick_chart":
            from .mcp._data.token_candlestick_chart import chart_from_history
            return chart_from_history(
                self.history_root, self._reader(), row["token_address"], row["first_buy_timestamp"],
                before_block=row["first_buy_block_id"], window_minutes=window_minutes,
                interval_seconds=interval_seconds, window_end=window_end,
                swap_loader=lambda: self._get_cached_token_swaps(id),
                launch_loader=lambda: self._cached_launches(id, include_graduation_time=False),
            )
        if tool == "wallet_rolling_returns":
            return pa.Table.from_pylist([self._wallet_settlement(id)["summary"]])
        if tool == "wallet_closed_projects":
            return self._wallet_settlement(id)["closed_projects"]
        if tool == "wallet_open_positions":
            return self._wallet_settlement(id)["open_positions"]
        if tool == "timing_entry_context":
            # Timing uses the same price tie-break as Coin and skips open-position
            # mark lookups because sizing depends only on closed projects.
            return queries.timing_entry_context(
                self.history_root, self._reader(), row["token_address"],
                row["wallet_address"], row["first_trade"], row["first_buy_timestamp"],
                before_block=row["first_buy_block_id"],
                swaps=self._token_swaps_cache.get(id),
                launches=self._cached_launches(id, include_graduation_time=False),
            )
        if tool == "token_comment_bot":
            return queries.token_comment_bot(self.history_root, row["token_address"],
                                             row["first_buy_timestamp"])
        if tool == "token_replies":
            return queries.token_replies(self.history_root, row["token_address"],
                                         row["first_buy_timestamp"])
        raise ValueError(f"unknown context tool: {tool}")

    def token_history(self, id):
        return self._history(id, False)

    def wallet_history(self, id):
        return self._history(id, True)


def checked_sample(evaluation, sample):
    """Resolve exactly the same usable observation the evaluator issued."""
    if not isinstance(sample, Mapping) or type(sample.get("sample_id")) is not str:
        raise ValueError("an issued sample with its identity and first trade is required")
    record = evaluation.issued.get(sample["sample_id"])
    if record is None:
        raise ValueError("sample was not issued by this Evaluation")
    row = record[2]
    if any(k not in sample or type(sample[k]) is not type(row[k]) or sample[k] != row[k]
           for k in SAMPLE_COLUMNS):
        raise ValueError("sample identity or first-trade observation was changed")
    return row


def evidence_page(table, offset, limit, *, reverse=False):
    """Return a JSON-ready page without requiring a public tool registry."""
    total = table.num_rows
    if reverse:
        if offset >= total:
            rows = []
        else:
            hi = total - offset
            lo = max(0, hi - limit)
            rows = table.slice(lo, hi - lo).to_pylist()
            rows.reverse()
    else:
        rows = table.slice(offset, limit).to_pylist()
    for row in rows:
        for key, value in row.items():
            if isinstance(value, datetime.datetime):
                row[key] = value.isoformat()
    return {"rows": rows, "count": total,
            "next_offset": offset + len(rows) if offset + len(rows) < total else None}


def tool_schema(name, description, **properties):
    """Provider-neutral signature for one endpoint, with no identity/cutoff args."""
    schema = {
        "type": "object", "additionalProperties": False,
        "properties": {
            "limit": {"type": "integer", "minimum": 1, "maximum": 1000, "default": 100,
                      "description": "Rows per page. Larger pages use more input tokens."},
            "offset": {"type": "integer", "minimum": 0, "default": 0,
                       "description": "Zero-based row offset. next_offset follows the full page in the same order. If display clips rows, summarize before printing or retry this offset with a smaller limit."},
            **deepcopy(properties),
        },
    }
    if name == "token_candlestick_chart":
        schema["dependentRequired"] = {
            "interval_seconds": ["window_minutes"],
            "window_end": ["window_minutes"],
        }
    description += " Returns rows, total count and next_offset (null at end)."
    return {"name": name, "description": description, "input_schema": schema}


_TOOL_DESCRIPTIONS = {
    "token_metadata": "Read verified launch identity (name and symbol), launch/graduation status and any available pre-decision snapshot fields. Missing fields are not evidence of absence.",
    "token_market_summary": "Read a point-in-time market snapshot: price/ATH/drawdown, recent 1m/5m/15m flow, creator activity, and buyer concentration.",
    "token_history": "Read pre-decision token swaps: time, block, trader, input/output tokens, amounts and USD values. History can span many pages.",
    "wallet_history": "Read pre-decision wallet swaps: time, block, input/output tokens, amounts and USD values. History can span many pages.",
    "timing_amount_quantity": "Read the observed first-buy amounts and TRAIN threshold status.",
    "timing_entry_context": "Read point-in-time entry coordinates: age since launch, entry vs prior ATH/latest price, sizing vs wallet median, and recent flow.",
    "token_replies": "Read pre-decision reply IDs, timestamps and author addresses. A total count of zero means no visible replies.",
    "token_transfers": "Read pre-decision transfers: block, time, sender, recipient and reported token amount.",
    "token_launches": "Read launch facts and graduation status at the decision.",
    "wallet_rolling_returns": "Read realized wallet returns, win rate, return distribution, sizing/hold stats, and open-position totals.",
    "wallet_closed_projects": "Read per-token realized closed-project history with ROI, cost, and hold duration (newest first by default).",
    "wallet_open_positions": "Read per-token open positions with point-in-time SOL/USD marks (newest first by default).",
    "token_early_buy_signals": "Read early non-creator buy signals: block ranges, buys, buyers and whether each range is covered. A null match is inconclusive.",
    "token_ohlcv": "Read point-in-time candle bars with explicit quote units (supports order='asc' or 'desc').",
    "token_gradual_bundle_evidence": "Link transfers and staggered buys; returns status, counts, block ranges and example links. May scan both trade and transfer history.",
    "token_bump_evidence": "Read transfer-linked bump trading evidence, match and reason. May scan both trade and transfer history.",
    "token_comment_bot": "Read visible, annotated, Bot-labelled and unknown reply counts. Three Bot labels qualify; a null match is inconclusive.",
    "token_candlestick_chart": "Render a point-in-time candlestick and SOL-volume PNG with time bounds and bar metadata. Includes image processing in addition to aggregation.",
}

_CHART_ARGS = {
    "window_minutes": {"type": "integer", "minimum": 1, "maximum": 2**63 - 1,
                       "description": f"Fixed lookback in minutes (at most {MAX_CHART_SLOTS} bars at the selected interval). Omit all window fields for the adaptive overview."},
    "interval_seconds": {"type": "integer", "minimum": 1, "maximum": MAX_CHART_INTERVAL_SECONDS,
                         "description": "Bar width for a fixed window; requires window_minutes. If omitted for a fixed window, bars are 60 seconds wide."},
    "window_end": {"type": "string", "format": "date-time", "pattern": f"^{CUTOFF_TIMESTAMP_PATTERN}$",
                   "description": "End of a fixed window, with an explicit timezone, no later than the decision time. Requires window_minutes. Defaults to the decision time."},
}

_ORDER_ASC_ARG = {
    "order": {"type": "string", "enum": ["asc", "desc"], "default": "asc",
              "description": "Sort direction: 'asc' (oldest first, default) or 'desc' (newest first)."},
}

_ORDER_DESC_ARG = {
    "order": {"type": "string", "enum": ["asc", "desc"], "default": "desc",
              "description": "Sort direction: 'desc' (newest first, default) or 'asc' (oldest first)."},
}


def _extra_schema_args(name):
    if name == "token_candlestick_chart":
        return _CHART_ARGS
    if name in _ASC_ORDER_TOOLS:
        return _ORDER_ASC_ARG
    if name in _DESC_ORDER_TOOLS:
        return _ORDER_DESC_ARG
    return {}


class _SampleTools:
    def __init__(self, view, sample_id):
        self.names = view.names
        self.__view = view
        self.__sample_id = sample_id

    @property
    def tool_schemas(self):
        return tuple(tool_schema(name, _TOOL_DESCRIPTIONS[name], **_extra_schema_args(name))
                     for name in self.names)

    def get(self, name, *, limit=100, offset=0, order=None,
            window_minutes=None, interval_seconds=None, window_end=None):
        return self.__view.get(
            name, id=self.__sample_id, limit=limit, offset=offset, order=order,
            window_minutes=window_minutes, interval_seconds=interval_seconds, window_end=window_end,
        )

    __call__ = get


class AgentView:
    def __init__(self, evaluation):
        self.__eval = evaluation

    @property
    def names(self):
        base = ('token_history', 'wallet_history', 'timing_amount_quantity')
        if self.__eval.has_context_tools():
            return (
                *base,
                'token_metadata', 'token_market_summary',
                'token_replies', 'token_transfers', 'token_launches',
                'wallet_rolling_returns', 'wallet_closed_projects', 'wallet_open_positions',
                'timing_entry_context',
                'token_early_buy_signals', 'token_ohlcv',
                'token_gradual_bundle_evidence', 'token_bump_evidence', 'token_comment_bot',
                'token_candlestick_chart',
            )
        return base

    def for_sample(self, sample_id):
        if type(sample_id) is not str or sample_id not in self.__eval.issued:
            raise ValueError('unissued sample id')
        return _SampleTools(self, sample_id)

    def get(self, tool, *, id, limit=100, offset=0, order=None,
            window_minutes=None, interval_seconds=None, window_end=None):
        if (tool not in self.names or type(limit) is not int or not 1 <= limit <= 1000
                or type(offset) is not int or offset < 0 or type(id) is not str or id not in self.__eval.issued):
            raise ValueError("invalid tool, unissued sample id or pagination")
        if order is not None:
            if tool not in _ORDERABLE_TOOLS or order not in ("asc", "desc"):
                raise ValueError("invalid order parameter for this tool")
        if window_minutes is not None or interval_seconds is not None or window_end is not None:
            if (tool != "token_candlestick_chart" or type(window_minutes) is not int
                    or not 1 <= window_minutes <= 2**63 - 1):
                raise chart_error("window_minutes requires a candle chart and a positive int64",
                                  "parameter_dependency" if window_minutes is None or tool != "token_candlestick_chart" else "parameter_value")
            if interval_seconds is not None and (type(interval_seconds) is not int or interval_seconds < 1):
                raise chart_error("interval_seconds must be a positive integer", "parameter_value")
            if window_end is not None and type(window_end) is not str:
                raise chart_error("window_end must be an ISO timestamp with timezone", "parameter_value")
            t = self.__eval._context(id, tool, window_minutes, interval_seconds, window_end)
            return evidence_page(t, offset, limit)
        if tool == "wallet_history":
            return self.__eval._history_page(id, offset, limit, wallet=True, order=order or "asc")
        if tool == "token_history":
            return self.__eval._history_page(id, offset, limit, wallet=False, order=order or "asc")
        t = self.__eval._context(id, tool)
        # _ASC_ORDER_TOOLS tables are stored ascending; _DESC_ORDER_TOOLS tables are stored descending.
        if tool in _ASC_ORDER_TOOLS:
            reverse = (order == "desc")
        elif tool in _DESC_ORDER_TOOLS:
            reverse = (order == "asc")
        else:
            reverse = False
        page = evidence_page(t, offset, limit, reverse=reverse)
        if tool == "timing_amount_quantity":
            page["rows"] = [timing_display(row) for row in page["rows"]]
        return page
