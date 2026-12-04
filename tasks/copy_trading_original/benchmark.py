"""Original-paper benchmark trusted sampling, evidence cutoff, and scoring."""
from functools import lru_cache
import datetime
from pathlib import Path
from collections import defaultdict
from collections.abc import Mapping
from copy import deepcopy
import bisect,json,random
import pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq
PRIOR_COLUMN='wallet_prior_tokens'
PAPER_COLUMN='is_paper_sample'
TASK_FILENAME='copy_trading.parquet'
SAMPLE_COLUMNS=('sample_id','token_address','wallet_address','first_buy_timestamp',
                'first_buy_block_id','first_trade')
SCORE_COLUMNS=('sample_id','profitable','outcome')

class Evaluation:
    def __init__(self,root,history_root=None,*,labels_path=None):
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
    def from_dataset(cls, data_root, *, labels_path=None):
        """Open the task payload in the trusted runner, never in the answering agent."""
        from .mcp._data._history_layout import dataset_directory
        return cls(dataset_directory(data_root) / 'tasks' / 'copy_trading', data_root,
                   labels_path=labels_path)

    def has_context_tools(self):
        if self.history_root is None:
            return False
        from .mcp._data._history_layout import dataset_directory
        data = dataset_directory(self.history_root)
        return all((data / t / f'{t}.parquet').is_file() for t in ('launches','replies','transfers'))

    def sample(self,n,*,seed,label=False,scope='paper',min_wallet_prior_tokens=16):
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
        if self.history_root is None:
            raise ValueError("a pinned MEMEBench dataset root is required")
        # Dataset files are input only. Never resolve Python from the data mount.
        from .mcp._data._history import HistoryReader
        return HistoryReader.from_root(self.history_root)

    @lru_cache(maxsize=16)
    def _context(self, id, tool):
        row = self.issued[id][2]
        if self.history_root is None:
            raise ValueError("a pinned MEMEBench dataset root is required")
        from .mcp import _data as queries
        if tool in ("token_early_buy_signals", "token_bump_evidence"):
            return getattr(queries, tool)(
                self.history_root, self._reader(), row["token_address"],
                row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
            )
        if tool == "wallet_rolling_returns":
            # Original Wallet projects only closed-round statistics; live marks
            # for open holdings do not enter any of its nine fields.
            result = queries.wallet_rolling_returns(
                self._reader(), self.history_root, row["wallet_address"],
                row["first_buy_timestamp"], before_block=row["first_buy_block_id"],
                exclude_token=row["token_address"], include_open_marks=False,
            )
            return pa.Table.from_pylist([result])
        if tool == "token_candlestick_chart":
            from .mcp._data.token_candlestick_chart import chart_from_history
            return chart_from_history(
                self.history_root, self._reader(), row["token_address"], row["first_buy_timestamp"],
                before_block=row["first_buy_block_id"],
            )
        if tool == "token_comment_bot":
            return queries.token_comment_bot(self.history_root, row["token_address"],
                                           row["first_buy_timestamp"])
        if tool == "token_replies":
            return queries.token_replies(self.history_root, row["token_address"],
                                         row["first_buy_timestamp"])
        raise ValueError("not an original-paper evidence reader")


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
