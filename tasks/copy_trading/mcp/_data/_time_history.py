"""History reader for one immutable canonical Parquet and two exact row indexes.

Local public functions select this backend via HistoryReader.from_root. Method names,
strict cutoff filters, output columns and time/block ordering match HistoryReader.
"""
from __future__ import annotations
from bisect import bisect_left, bisect_right
from contextlib import ExitStack
import mmap
from pathlib import Path
import sys
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from ._row_index_format import MAGIC,HEADER,U64,layout
from ._history_layout import TIME,BLOCK,IDENTITY,SORT_BLOCK_HISTORY,footer_fingerprint
from ._history import HistoryReader,_validate_address,_cutoff_ticks,_MIN_I64,_MAX_I64

class Postings:
    def __init__(self,path,rows,fp):
        self.file=path.open('rb'); self.mm=None
        try:
            self.mm=mmap.mmap(self.file.fileno(),0,access=mmap.ACCESS_READ)
            tag,version,self.width,n,self.keys,self.npost,stored=HEADER.unpack_from(self.mm,0)
            if (tag!=MAGIC or version!=1 or n!=rows or stored!=fp or not 0<self.width<=1024):
                raise ValueError('index identity or format mismatch')
            self.names,self.offsets,self.rows,size=layout(self.width,self.keys,self.npost)
            if size!=len(self.mm):raise ValueError('index length mismatch')
        except BaseException:self.close();raise
    def close(self):
        if self.mm is not None:self.mm.close();self.mm=None
        self.file.close()
    def locate(self,key):
        raw=key.encode()
        if len(raw)>self.width or b'\0' in raw:return 0,0
        raw=raw.ljust(self.width,b'\0');lo,hi=0,self.keys
        while lo<hi:
            i=(lo+hi)//2; start=self.names+i*self.width
            val=self.mm[start:start+self.width]
            if val<raw:lo=i+1
            elif val>raw:hi=i
            else:
                l=U64.unpack_from(self.mm,self.offsets+8*i)[0]
                r=U64.unpack_from(self.mm,self.offsets+8*(i+1))[0]
                if not 0<=l<=r<=self.npost:raise ValueError('invalid posting extent')
                return l,r
        return 0,0
    def groups(self,key,starts,max_row):
        l,r=self.locate(key)
        with memoryview(self.mm)[self.rows+l*4:self.rows+r*4].cast('I') as ids:
            pos=0; last=bisect_left(ids,max_row)
            while pos<last:
                rg=bisect_right(starts,ids[pos])-1
                end=bisect_left(ids,starts[rg+1],pos,last)
                if end<=pos:raise ValueError('invalid row ID')
                # Return a normal Python-owned Arrow buffer. It never pins the mmap.
                buf=pa.py_buffer(ids[pos:end].tobytes())
                sub=pa.Array.from_buffers(pa.uint32(),end-pos,[None,buf])
                yield rg,pc.subtract(sub,pa.scalar(starts[rg],type=pa.uint32()))
                pos=end

class CanonicalHistoryReader:
    def __init__(self,parquet,index_dir=None):
        if sys.byteorder!='little':raise ValueError('little-endian required')
        parquet=Path(parquet);d=Path(index_dir) if index_dir is not None else parquet.parent
        self.resources=ExitStack()
        try:
            self.pf=self.resources.enter_context(pq.ParquetFile(parquet));self.schema=self.pf.schema_arrow
            self.timestamp_type=self.schema.field(TIME).type
            fp=bytes.fromhex(footer_fingerprint(parquet))
            self.post={}
            for k in ('coin','trader'):
                obj=Postings(d/(k+'.index'),self.pf.metadata.num_rows,fp)
                self.resources.callback(obj.close);self.post[k]=obj
            self.starts=[0];self.min_ts=[];self.min_blocks=[]
            for i in range(self.pf.num_row_groups):
                g=self.pf.metadata.row_group(i);self.starts.append(self.starts[-1]+g.num_rows)
                t=g.column(self.schema.get_field_index(TIME)).statistics
                if t is None or not t.has_min_max or t.null_count!=0:raise ValueError('time statistics missing')
                self.min_ts.append(t.min_raw)
                b=g.column(self.schema.get_field_index(BLOCK)).statistics
                self.min_blocks.append(b.min if b is not None and b.has_min_max else None)
            if self.min_ts!=sorted(self.min_ts):raise ValueError('canonical time order missing')
        except BaseException:self.close();raise
    def close(self):self.resources.close()
    def __enter__(self):return self
    def __exit__(self,*_):self.close()
    def _read(self,kind,key,cutoff,mode):
        _validate_address(key); col=TIME if mode=='time' else BLOCK
        if mode=='time':
            c=_cutoff_ticks(cutoff,self.timestamp_type.unit)
            max_row=self.starts[bisect_left(self.min_ts,c)]
            scalar=None if c>_MAX_I64 or c<=_MIN_I64 else pa.scalar(c,type=self.timestamp_type)
        else:
            scalar=HistoryReader._block_cutoff(self,cutoff);c=int(cutoff);max_row=self.starts[-1]
        tables=[]
        for rg,loc in self.post[kind].groups(key,self.starts,max_row):
            if mode=='block' and self.min_blocks[rg] is not None and self.min_blocks[rg]>=c:continue
            tab=self.pf.read_row_group(rg,use_threads=False).take(loc)
            if scalar is not None:tab=tab.filter(pc.less(tab[col],scalar))
            if len(tab):tables.append(tab)
        if not tables:return pa.Table.from_batches([],schema=self.schema)
        ans=pa.concat_tables(tables)
        return ans if mode=='time' else ans.sort_by(SORT_BLOCK_HISTORY)
    def latest_coin_match(self, key, before, before_block, columns, qualifies):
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
        for i in range(len(groups)-1, -1, -1):
            rg, loc = groups[i]
            if block is not None and self.min_blocks[rg] is not None and self.min_blocks[rg]>=before_block:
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
                prior = groups[i-1][0] if i else None
                if prior is None:
                    break
                max_ts = self.pf.metadata.row_group(prior).column(self.schema.get_field_index(TIME)).statistics.max
                if max_ts < newest[TIME]:
                    break
        return newest

    def read_trading_history(self,token_address,t):return self._read('coin',token_address,t,'time')
    def get_history_of_trader(self,trader_address,t):return self._read('trader',trader_address,t,'time')
    def read_trading_history_before_block(self,token_address,before_block):
        return self._read('coin',token_address,before_block,'block')
    def get_history_of_trader_before_block(self,trader_address,before_block):
        return self._read('trader',trader_address,before_block,'block')
