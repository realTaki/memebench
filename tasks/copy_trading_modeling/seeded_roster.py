"""Seeded chronological Modeling roster, built only by the trusted runner."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import random
import stat
from typing import NamedTuple

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .intake import Binding, ID, TIME, BLOCK, PRIOR, PAPER, require, utc, parse_time
from tasks.copy_trading_zeroshot.inputs import TASK_FILENAME
from tasks.copy_trading_zeroshot.release import dataset_identity, examples_version, verify_files

SCHEMA = "memebench-copy-trading-modeling-seeded-v1"
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
FIT_SECONDS = 1800
DEFAULT_SEED = 42
DEFAULT_SIZE = 200


def live_seconds(size):
    require(type(size) is int and size > 0, "size must be a positive integer")
    return 30 * size


class SeededRoster(NamedTuple):
    cutoff: datetime
    bindings: tuple[Binding, ...]
    commitment: str
    seed: int
    population_start: datetime
    population_end: datetime
    paper_sample: bool = True

    @property
    def size(self):
        return len(self.bindings)


def ticks(stamp):
    delta = utc(stamp) - EPOCH
    return (delta.days * 86400 + delta.seconds) * 1000 + delta.microseconds // 1000


def stamp(value):
    return EPOCH + timedelta(milliseconds=value)


def seeded_cutoff(start, end, seed):
    require(type(seed) is int and type(start) is int and type(end) is int and end > start,
            "nonempty event-time span and integer seed required")
    # The middle half of elapsed calendar time, not the 25th/75th percentiles of rows.
    span = end - start
    lo, hi = start + (span + 3) // 4, start + (3 * span) // 4
    require(lo <= hi, "event-time span is too short")
    rng = random.Random(seed)
    return rng.randint(lo, hi), rng


def eligible(page, paper_sample=False):
    mask=pc.and_kleene(pc.greater_equal(page[PRIOR],16),pc.is_valid(page[TIME]))
    if paper_sample:mask=pc.and_kleene(mask,page[PAPER])
    return pc.fill_null(mask,False)


def schema_check(f):
    expected = {ID: pa.binary(16), TIME: pa.timestamp("ms", tz="UTC"), BLOCK: pa.int64(),
                PRIOR: pa.uint32(), PAPER: pa.bool_()}
    require(all(f.schema_arrow.get_field_index(k) >= 0 and f.schema_arrow.field(k).type == v
                for k,v in expected.items()), "invalid Modeling signal release schema")


def post_indices(page, cutoff, paper_sample):
    return pc.indices_nonzero(pc.and_kleene(eligible(page,paper_sample), pc.greater(pc.cast(page[TIME], pa.int64()), cutoff)))


def select(f, seed, size, paper_sample=True):
    """Sample uniformly without replacement after a seed-derived time cutoff.

    Three metadata-only passes; keep one projected row group and O(n) matches,
    never read the label/return columns or copy the full examples table.
    """
    live_seconds(size)
    schema_check(f)
    fields = [TIME, PRIOR, PAPER]
    first = last = None
    total = 0
    for g in range(f.num_row_groups):
        page = f.read_row_group(g, columns=fields)
        time = pc.filter(pc.cast(page[TIME],pa.int64()), eligible(page))
        if len(time):
            span = pc.min_max(time).as_py()
            first = span["min"] if first is None else min(first, span["min"])
            last = span["max"] if last is None else max(last, span["max"])
            total += len(time)
    require(first is not None and last > first, "eligible signal time span is empty")
    cut, rng = seeded_cutoff(first, last, seed)
    counts = []
    for g in range(f.num_row_groups):
        page = f.read_row_group(g, columns=fields)
        counts.append(len(post_indices(page,cut,paper_sample)))
    population = sum(counts)
    require(size <= population, f"requested {size} signals but only {population} are strictly after the seeded cutoff")
    ranks = sorted(rng.sample(range(population), size))
    cursor = start = 0
    selected = []
    for g, count in enumerate(counts):
        end = start + count
        if cursor < len(ranks) and ranks[cursor] < end:
            page = f.read_row_group(g, columns=[*fields,ID,BLOCK])
            ix = post_indices(page,cut,paper_sample)
            while cursor < size and ranks[cursor] < end:
                idx = ix[ranks[cursor]-start].as_py()
                sid, ts, block = (page[k][idx].as_py() for k in (ID,TIME,BLOCK))
                require(type(sid) is bytes and len(sid)==16 and type(block) is int, "invalid sampled signal identity")
                selected.append((utc(ts),block,sid,g,idx))
                cursor += 1
        start = end
    require(cursor == size and len({r[2] for r in selected}) == size, "duplicate or missing sampled signal")
    selected.sort(key=lambda r:(r[0],r[1],r[2]))
    return stamp(first),stamp(last),stamp(cut),total,population,tuple(Binding(i,g,idx,t,b,sid) for i,(t,b,sid,g,idx) in enumerate(selected,1))


def roster_doc(shared, examples, seed, size, commit, paper_sample=True):
    task_version=verify_files(Path(shared),Path(examples))
    with pq.ParquetFile(Path(examples)/TASK_FILENAME) as f:
        start,end,cut,total,post,bindings=select(f,seed,size,paper_sample)
    return {"schema":SCHEMA,"canonical_commit":commit,"dataset":dataset_identity(task_version),
            "seed":seed,"size":size,"paper_sample":paper_sample,"population_start":start.isoformat(),"population_end":end.isoformat(),
            "cutoff":cut.isoformat(),"eligible_signals":total,"post_cutoff_eligible_signals":post,
            "fit_seconds":FIT_SECONDS,"shared_live_seconds":live_seconds(size),
            "ordered_identity_sha256":sha256(b"".join(b.sample_id for b in bindings)).hexdigest(),
            "cases":[{"ordinal":b.ordinal,"row_group":b.row_group,"offset":b.offset,"signal_time":b.time.isoformat(),
                      "signal_block":b.block,"opaque_id_sha256":sha256(b.sample_id).hexdigest()} for b in bindings]}


def write_roster(path, doc):
    raw=json.dumps(doc,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"wb") as out:
        out.write(raw);out.flush();os.fsync(out.fileno())
    return sha256(raw).hexdigest()


def load_seeded_roster(mounts, path, digest):
    """Verify the owner-private generated roster and selected source rows only."""
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as file:
        meta=os.fstat(file.fileno())
        require(stat.S_ISREG(meta.st_mode) and meta.st_uid==os.geteuid() and not meta.st_mode&0o077,
                "expected an owner-only regular roster")
        raw=file.read()
    require(sha256(raw).hexdigest()==digest,"roster digest mismatch")
    doc=json.loads(raw)
    require(doc["schema"]==SCHEMA and doc["dataset"]==dataset_identity(examples_version(mounts.task)),"unexpected roster release")
    seed,size=doc["seed"],doc["size"]
    paper_sample=doc["paper_sample"];require(type(paper_sample)is bool,"invalid paper-sample scope")
    require(doc["fit_seconds"]==FIT_SECONDS and doc["shared_live_seconds"]==live_seconds(size),"incorrect Modeling timing")
    start,end,cut=map(parse_time,(doc["population_start"],doc["population_end"],doc["cutoff"]))
    require(ticks(cut)==seeded_cutoff(ticks(start),ticks(end),seed)[0] and len(doc["cases"])==size,
            "incorrect seeded time cutoff or roster size")
    bindings=[]
    by_group={}
    with pq.ParquetFile(mounts.task/TASK_FILENAME) as f:
        schema_check(f)
        for ordinal,row in enumerate(doc["cases"],1):
            g,o=row["row_group"],row["offset"]
            require(row["ordinal"]==ordinal and type(g)is int and 0<=g<f.num_row_groups and type(o)is int and 0<=o<f.metadata.row_group(g).num_rows,"bad case coordinates")
            by_group.setdefault(g,[]).append((ordinal,o,row))
        out=[None]*size
        for g,rows in by_group.items():
            page=f.read_row_group(g,columns=[ID,TIME,BLOCK,PRIOR,PAPER])
            for ordinal,o,row in rows:
                sid,t,b,prior,paper=(page[k][o].as_py() for k in [ID,TIME,BLOCK,PRIOR,PAPER])
                require(type(sid)is bytes and len(sid)==16 and sha256(sid).hexdigest()==row["opaque_id_sha256"]
                        and utc(t)==parse_time(row["signal_time"]) and utc(t)>cut and b==row["signal_block"]
                        and (not paper_sample or paper is True) and prior>=16,"sample source, strict cutoff or eligibility changed")
                out[ordinal-1]=Binding(ordinal,g,o,utc(t),b,sid)
        bindings=tuple(out)
    require(len({b.sample_id for b in bindings})==size and all((a.time,a.block,a.sample_id)<(b.time,b.block,b.sample_id) for a,b in zip(bindings,bindings[1:])),"duplicate or out-of-order Modeling roster")
    require(sha256(b"".join(b.sample_id for b in bindings)).hexdigest()==doc["ordered_identity_sha256"],"ordered identity commitment mismatch")
    return SeededRoster(cut,bindings,digest,seed,start,end,paper_sample)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--shared',type=Path,required=True);p.add_argument('--examples',type=Path,required=True)
    p.add_argument('--seed',type=int,default=DEFAULT_SEED);p.add_argument('--size',type=int,default=DEFAULT_SIZE)
    p.add_argument('--paper-sample',action=argparse.BooleanOptionalAction,default=True)
    p.add_argument('--commit',required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    doc=roster_doc(a.shared,a.examples,a.seed,a.size,a.commit,a.paper_sample);digest=write_roster(a.output,doc)
    print(json.dumps({k:doc[k] for k in ("seed","size","paper_sample","population_start","population_end","cutoff","eligible_signals","post_cutoff_eligible_signals","fit_seconds","shared_live_seconds","ordered_identity_sha256")}|{"roster_sha256":digest}),flush=True)

if __name__=='__main__':main()
