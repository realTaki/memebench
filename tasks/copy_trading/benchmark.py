"""Modern benchmark trusted sampling, evidence cutoff, and scoring."""
from functools import lru_cache
import datetime
from pathlib import Path
from collections import defaultdict
from collections.abc import Mapping
from copy import deepcopy
import bisect,json,random,sys
import pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq

from ._timing_display import timing_display
PRIOR_COLUMN='wallet_prior_tokens'
PAPER_COLUMN='is_paper_sample'
TASK_FILENAME='copy_trading.parquet'
SAMPLE_COLUMNS=('sample_id','token_address','wallet_address','first_buy_timestamp',
                'first_buy_block_id','first_trade')
SCORE_COLUMNS=('sample_id','profitable','outcome')

class Evaluation:
    def __init__(self,root,history_root=None,*,timing_train_profile=None,labels_path=None):
        root=Path(root)
        merged=root/TASK_FILENAME
        if merged.is_file():
            if labels_path is not None:
                raise ValueError('labels_path is only supported for legacy split releases')
            self.x=self.y=pq.ParquetFile(merged)
            self.groups=[{'row_group':i,'rows':self.x.metadata.row_group(i).num_rows}
                         for i in range(self.x.num_row_groups)]
            for field, dtype in ((PAPER_COLUMN,pa.bool_()), (PRIOR_COLUMN,pa.uint32()),
                                 ('profitable',pa.bool_()), ('outcome',pa.string()),
                                 ('net_swap_cashflow_usd',pa.float64())):
                if field not in self.x.schema_arrow.names or self.x.schema_arrow.field(field).type!=dtype:
                    raise ValueError(f'invalid canonical task field: {field}')
        else:
            self.groups=json.loads((root/'manifest.json').read_text())
            self.x=pq.ParquetFile(root/'samples.parquet')
            self.y=pq.ParquetFile(Path(labels_path) if labels_path is not None else root/'labels.parquet')
        schema=self.x.schema_arrow
        if not set(SAMPLE_COLUMNS).issubset(schema.names):
            raise ValueError('missing decision sample columns')
        self._has_paper_column=PAPER_COLUMN in schema.names
        if self._has_paper_column and schema.field(PAPER_COLUMN).type!=pa.bool_():
            raise ValueError('is_paper_sample must be a Boolean column')
        # Positive allowlist: co-located outcomes and future columns cannot enter agent samples.
        self._sample_columns=list(SAMPLE_COLUMNS)
        self.issued={};self.verified=set();self.history_root=Path(history_root).resolve() if history_root else None
        self.code_root = Path(__file__).resolve().parents[2]
        if timing_train_profile is not None:
            from tools.timing_amount_quantity import validate_train_profile
            timing_train_profile = validate_train_profile(timing_train_profile)
        self._timing_train_profile = timing_train_profile
        if not isinstance(self.groups,list) or self.x.num_row_groups!=self.y.num_row_groups or self.x.num_row_groups!=len(self.groups):
            raise ValueError('sample/label/manifest row-group count mismatch')
        for i,group in enumerate(self.groups):
            if (not isinstance(group,dict) or type(group.get('row_group')) is not int
                    or group['row_group']!=i or type(group.get('rows')) is not int
                    or group['rows']!=self.x.metadata.row_group(i).num_rows
                    or group['rows']!=self.y.metadata.row_group(i).num_rows):
                raise ValueError(f'sample/label/manifest row-group mismatch at {i}')
            if self._has_paper_column:
                if set(group)!={'row_group','rows'}:
                    raise ValueError('tagged samples require a manifest with only row_group and rows')
            elif type(group.get('paper')) is not bool:
                raise ValueError('legacy samples require a Boolean paper flag per manifest row group')

    @classmethod
    def from_dataset(cls, data_root, *, timing_train_profile=None, labels_path=None):
        """Open the task payload in the trusted runner, never in the answering agent."""
        from tools._history_layout import dataset_directory
        return cls(dataset_directory(data_root) / 'tasks' / 'copy_trading', data_root,
                   timing_train_profile=timing_train_profile, labels_path=labels_path)

    def has_context_tools(self):
        if self.history_root is None or not (self.code_root / 'tools' / '_history.py').is_file():
            return False
        from tools._history_layout import dataset_directory
        data = dataset_directory(self.history_root)
        return all((data / t / f'{t}.parquet').is_file() for t in ('launches','replies','transfers'))

    def sample(self,n,*,seed,label=False,scope='all',min_wallet_prior_tokens=16):
        """Sample without replacement; defaults to 16 distinct eligible wallet mints before entry. Pass 0 to disable."""
        if type(n) is not int or not 1<=n<=10000 or type(seed) is not int:raise ValueError('invalid n/seed')
        if type(label) is not bool:raise ValueError('label must be a Boolean')
        if scope not in ('all','paper'):raise ValueError('invalid scope')
        if type(min_wallet_prior_tokens) is not int or min_wallet_prior_tokens<0:
            raise ValueError('min_wallet_prior_tokens must be a nonnegative integer')
        filter_paper=scope=='paper' and self._has_paper_column
        gg=[x for x in self.groups if scope=='all' or filter_paper or x['paper']]
        c=[0]
        selected={}
        for g in gg:
            available=g['rows']
            ix=g['row_group']
            mask=self._paper_flags(ix) if filter_paper else None
            if min_wallet_prior_tokens:
                col=self._prior_counts(ix)
                prior=(pc.greater_equal(col,min_wallet_prior_tokens)
                       if min_wallet_prior_tokens<=2**32-1 else None)
                if prior is None:
                    selected[ix]=pa.array([],type=pa.uint64())
                    available=0
                    c.append(c[-1])
                    continue
                mask=prior if mask is None else pc.and_(mask,prior)
            if mask is not None:
                offsets=pc.indices_nonzero(mask)
                selected[ix]=offsets
                available=len(offsets)
            c.append(c[-1]+available)
        if n>c[-1]:raise ValueError('not enough eligible samples')
        wanted=defaultdict(list);out=[None]*n
        for q,p in enumerate(random.Random(seed).sample(range(c[-1]),n)):
            ix=bisect.bisect_right(c,p)-1
            g=gg[ix]['row_group']; o=p-c[ix]
            if g in selected:o=selected[g][o].as_py()
            wanted[g].append((q,o))
        for g,rows in wanted.items():
            offsets=[o for _,o in rows]
            vals=self.x.read_row_group(g,columns=self._sample_columns).take(offsets).to_pylist()
            ys=self._labels(g).take(offsets).to_pylist() if label else None
            for i,((q,o),d) in enumerate(zip(rows,vals)):
                d['sample_id']=d['sample_id'].hex();d['first_buy_timestamp']=d['first_buy_timestamp'].isoformat()
                self.issued[d['sample_id']]=(g,o,{**d,'first_trade':dict(d['first_trade'])})
                if ys is not None:
                    y=ys[i]
                    if y['sample_id'].hex()!=d['sample_id'] or type(y['profitable']) is not bool:
                        raise ValueError('sample/label alignment mismatch')
                    d['label']=y['profitable']
                out[q]=d
        assert len({x['sample_id'] for x in out})==n
        return out
    def verify(self,id,prediction):
        if type(prediction) is not bool or id not in self.issued or id in self.verified:raise ValueError('invalid, unissued or already submitted prediction')
        g,o,_=self.issued[id];v=self._labels(g).slice(o,1).to_pylist()[0]
        if (v['sample_id'].hex()!=id or type(v['profitable']) is not bool
                or v['outcome'] not in ('profit','loss','break_even')):
            raise ValueError('sample/label alignment or outcome mismatch')
        self.verified.add(id)
        return {'correct':prediction==v['profitable'],'real_label':v['profitable']}


    def paper_membership(self, sample_id):
        """Return paper-cohort membership of an issued ID for trusted reporting only."""
        if type(sample_id) is not str or sample_id not in self.issued:
            raise ValueError('unissued sample id')
        g,o,_=self.issued[sample_id]
        if self._has_paper_column:
            return self._paper_flags(g)[o].as_py()
        return self.groups[g]['paper']

    @lru_cache(maxsize=24)
    def _paper_flags(self,g):
        col=self.x.read_row_group(g,columns=[PAPER_COLUMN])[PAPER_COLUMN]
        if col.null_count:
            raise ValueError('null paper-cohort membership')
        return col

    @lru_cache(maxsize=512)
    def _prior_counts(self,g):
        schema=self.x.schema_arrow
        if (PRIOR_COLUMN not in schema.names or
            schema.field(PRIOR_COLUMN).type!=pa.uint32()):
            raise ValueError('Positive min_wallet_prior_tokens requires the wallet_prior_tokens column in the task table')
        col=self.x.read_row_group(g,columns=[PRIOR_COLUMN])[PRIOR_COLUMN]
        if col.null_count:
            raise ValueError('null wallet prior token count')
        return col

    @lru_cache(maxsize=24)
    def _labels(self,g):
        return self.y.read_row_group(g,columns=list(SCORE_COLUMNS))
    @lru_cache(maxsize=1)
    def _reader(self):
        if self.history_root is None:raise ValueError('a pinned V3-compatible history root is required')
        tools_root=self.code_root/'tools'
        if (tools_root/'_history.py').is_file():
            sys.path.insert(0,str(self.code_root))
            from tools import _history as history
            expected=tools_root/'_history.py'
        elif (tools_root/'history.py').is_file():
            sys.path.insert(0,str(self.code_root))
            from tools import history
            expected=tools_root/'history.py'
        else:
            # An unmodified Kaggle V6 mount retains its packaged module path.
            tools_root = self.history_root / 'tools'
            sys.path.insert(0,str(tools_root))
            from memebench.tools import history
            expected=tools_root/'memebench/tools/history.py'
        if Path(history.__file__).resolve()!=expected.resolve():raise ImportError('history reader outside pinned mount')
        return history.HistoryReader.from_root(self.history_root)
    def _history(self,id,wallet):
        row=self.issued[id][2];t=datetime.datetime.fromisoformat(row['first_buy_timestamp'])
        r=self._reader()
        block = row['first_buy_block_id']
        if (self.code_root / 'tools' / '_history.py').is_file():
            from tools import token_history, wallet_history
            return (wallet_history(r, row['wallet_address'], t, before_block=block) if wallet
                    else token_history(r, row['token_address'], t, before_block=block))
        a=r.get_history_of_trader(row['wallet_address'],t) if wallet else r.read_trading_history(row['token_address'],t)
        return a.filter(pc.fill_null(pc.less(a['block_id'],pa.scalar(block,type=pa.int64())),False))
    @lru_cache(maxsize=16)
    def _context(self, id, tool, window_minutes=None, interval_seconds=None, window_end=None):
        row = self.issued[id][2]
        if tool == "timing_amount_quantity":
            from tools import timing_amount_quantity
            return pa.Table.from_pylist([timing_amount_quantity(
                row["first_trade"], train_profile=self._timing_train_profile,
            )])
        if self.history_root is None:
            raise ValueError("a pinned MEMEBench dataset root is required")
        self._reader()  # bind imports to the same verified dataset root as history
        import tools
        expected = self.code_root / "tools" / "__init__.py"
        if Path(getattr(tools, "__file__", "") or "").resolve() != expected.resolve():
            raise ImportError("context tools are unavailable on this dataset layout")
        if tool in ("token_early_buy_signals", "token_ohlcv",
                    "token_gradual_bundle_evidence", "token_bump_evidence"):
            return getattr(tools, tool)(
                self.history_root, self._reader(), row["token_address"],
                row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
            )
        if tool == "wallet_rolling_returns":
            result = tools.wallet_rolling_returns(
                self._reader(), self.history_root, row["wallet_address"],
                row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
                exclude_token=row["token_address"],
            )
            return pa.Table.from_pylist([result])
        if tool == "token_candlestick_chart":
            from tools.token_candlestick_chart import chart_from_history
            return chart_from_history(
                self.history_root, self._reader(), row["token_address"], row["first_buy_timestamp"],
                before_block=row["first_buy_block_id"], window_minutes=window_minutes,
                interval_seconds=interval_seconds, window_end=window_end,
            )
        if tool == "token_comment_bot":
            return tools.token_comment_bot(self.history_root, row["token_address"],
                                           row["first_buy_timestamp"])
        context = {"token_replies": tools.token_replies, "token_transfers": tools.token_transfers,
                   "token_launches": tools.token_launches}
        kwargs = {} if tool == "token_replies" else {"before_block": row["first_buy_block_id"]}
        return context[tool](self.history_root, row["token_address"], row["first_buy_timestamp"], **kwargs)

    def token_history(self,id):return self._history(id,False)
    def wallet_history(self,id):return self._history(id,True)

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


def evidence_page(table, offset, limit):
    """Return a JSON-ready page without requiring a public tool registry."""
    rows = table.slice(offset, limit).to_pylist()
    for row in rows:
        for key, value in row.items():
            if isinstance(value, datetime.datetime):
                row[key] = value.isoformat()
    return {"rows": rows, "count": table.num_rows,
            "next_offset": offset + len(rows) if offset + len(rows) < table.num_rows else None}


def tool_schema(name, description, **properties):
    """Provider-neutral signature for one endpoint, with no identity/cutoff args."""
    return {"name": name, "description": description, "input_schema": {
        "type": "object", "additionalProperties": False,
        "properties": {
            "limit": {"type": "integer", "minimum": 1, "maximum": 1000, "default": 100},
            "offset": {"type": "integer", "minimum": 0, "default": 0},
            **deepcopy(properties),
        },
    }}

_TOOL_DESCRIPTIONS = {
    "token_history": "Read swaps involving the sampled token before the decision.",
    "wallet_history": "Read the sampled wallet's swaps before the decision.",
    "timing_amount_quantity": "Read the observed first-buy amounts and TRAIN threshold status.",
    "token_replies": "Read dated replies for the sampled token before the decision.",
    "token_transfers": "Read observed transfers for the sampled token before the decision.",
    "token_launches": "Read launch facts and graduation status at the decision.",
    "wallet_rolling_returns": "Read realized wallet returns and evidence about open positions.",
    "token_early_buy_signals": "Read visible non-creator launch and early buys.",
    "token_ohlcv": "Read point-in-time candle bars with explicit quote units.",
    "token_gradual_bundle_evidence": "Read related transfers and staggered buys.",
    "token_bump_evidence": "Read transfer-linked bump trading evidence at the decision.",
    "token_comment_bot": "Read visible Bot-labelled reply counts; the threshold is three.",
    "token_candlestick_chart": "Render a point-in-time candlestick and SOL-volume image.",
}

_CHART_ARGS = {
    "window_minutes": {"type": "integer", "minimum": 1, "maximum": 2**63 - 1},
    "interval_seconds": {"type": "integer", "minimum": 1,
                         "description": "Bar width for a fixed window; requires window_minutes."},
    "window_end": {"type": "string", "format": "date-time",
                   "description": "Earlier end of a fixed window; requires window_minutes."},
}


class _SampleTools:
    def __init__(self, view, sample_id):
        self.names = view.names
        self.__view = view
        self.__sample_id = sample_id

    @property
    def tool_schemas(self):
        return tuple(tool_schema(name, _TOOL_DESCRIPTIONS[name],
                                 **(_CHART_ARGS if name == "token_candlestick_chart" else {}))
                     for name in self.names)

    def get(self, name, *, limit=100, offset=0, window_minutes=None, interval_seconds=None, window_end=None):
        return self.__view.get(name, id=self.__sample_id, limit=limit, offset=offset,
                               window_minutes=window_minutes, interval_seconds=interval_seconds, window_end=window_end)

    __call__ = get


class AgentView:
    def __init__(self,evaluation):self.__eval=evaluation

    @property
    def names(self):
        base = ('token_history', 'wallet_history', 'timing_amount_quantity')
        if self.__eval.has_context_tools():
            return (*base, 'token_replies', 'token_transfers', 'token_launches',
                    'wallet_rolling_returns', 'token_early_buy_signals', 'token_ohlcv',
                    'token_gradual_bundle_evidence', 'token_bump_evidence', 'token_comment_bot',
                    'token_candlestick_chart')
        return base

    def for_sample(self, sample_id):
        if type(sample_id) is not str or sample_id not in self.__eval.issued:
            raise ValueError('unissued sample id')
        return _SampleTools(self, sample_id)

    def get(self,tool,*,id,limit=100,offset=0,window_minutes=None,interval_seconds=None,window_end=None):
        history = {"token_history": self.__eval.token_history, "wallet_history": self.__eval.wallet_history}
        if (tool not in self.names or type(limit) is not int or not 1<=limit<=1000
                or type(offset) is not int or offset<0 or type(id) is not str or id not in self.__eval.issued):
            raise ValueError("invalid tool, unissued sample id or pagination")
        if window_minutes is not None or interval_seconds is not None or window_end is not None:
            if (tool != "token_candlestick_chart" or type(window_minutes) is not int
                    or not 1 <= window_minutes <= 2**63 - 1):
                raise ValueError("window_minutes requires a candle chart and a positive int64")
            if interval_seconds is not None and (type(interval_seconds) is not int or interval_seconds < 1):
                raise ValueError("interval_seconds must be a positive integer")
            if window_end is not None and type(window_end) is not str:
                raise ValueError("window_end must be an ISO timestamp with timezone")
            t = self.__eval._context(id, tool, window_minutes, interval_seconds, window_end)
        else:
            t = history[tool](id) if tool in history else self.__eval._context(id, tool)
        page = evidence_page(t, offset, limit)
        if tool == "timing_amount_quantity":
            page["rows"] = [timing_display(row) for row in page["rows"]]
        return page
