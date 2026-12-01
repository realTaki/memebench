"""Stage and fully verify Response + Decision columns without changing the source."""
import argparse
import math
from collections import Counter
from contextlib import closing
import json,os
from pathlib import Path
import sqlite3
import tempfile
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from label_reply_bots_decisions import filehash, wire, ro

LEGACY='is_bot_comment'
RESP='is_bot_comment_response'
DEC='is_bot_comment_decision'
PROB='bot_probability_decision'

def load_choices(resp_db,decision_db,source_sha,total,rows):
    with closing(ro(resp_db)) as r, closing(ro(decision_db)) as d:
        cfg=json.loads(d.execute('select j from config').fetchone()[0])
        r_cfg=json.loads(r.execute('select data from config').fetchone()[0])
        if r_cfg['source_sha256']!=source_sha or r_cfg['rows']!=rows:
            raise ValueError('text index provenance mismatch')
        if cfg['source_sha256']!=source_sha or cfg['distinct']!=total or cfg['rows']!=rows:
            raise ValueError('Decisions provenance mismatch')
        count,processed,spent,inp,cache,write=d.execute("select count(*),coalesce(sum(n),0),coalesce(sum(usd_micro),0),coalesce(sum(inp),0),coalesce(sum(cached),0),coalesce(sum(written),0) from packs where state='done'").fetchone()
        if processed!=total or d.execute("select count(*) from packs where state!='done'").fetchone()[0]:
            raise ValueError('Decisions is still incomplete or ambiguous')
        labels={i:(bool(b),score) for i,b,score in d.execute('select id,bot,score from labels')}
        if any(score is None or not math.isfinite(score) or not 0<=score<=1 for _,score in labels.values()):
            raise ValueError('invalid Decisions probability')
        unresolved=dict(d.execute('select id,reason from missing'))
        if len(labels)+len(unresolved)!=total or labels.keys()&unresolved.keys() or set(unresolved.values())-{'refusal','missing'}:
            raise ValueError('Unreconciled Decisions coverage')
        originals=dict(r.execute('select id,text from labels'))
        if len(originals)!=total or set(originals)!=labels.keys()|unresolved.keys():
            raise ValueError('Decision and source ID sets differ')
        results={t:labels.get(i,(None,None)) for i,t in originals.items()}
    if len(results)!=total:raise ValueError('Duplicate source text')
    return results,{**cfg,'requests':count,'source_texts':processed,'labeled_texts':len(labels),'bot_texts':sum(b for b,_ in labels.values()),'unresolved_texts':dict(Counter(unresolved.values())),'spend_usd':spent/1e6,'input_tokens':inp,'cached_tokens':cache,'cache_write_tokens':write}

def materialize(source,response_out,out,labels,meta,source_sha,expected_rows):
    if out.exists() or any(out.resolve()==p.resolve() for p in (source,response_out)):
        raise ValueError('output must be a fresh, different path')
    if filehash(source)!=source_sha:raise ValueError('source hash mismatch')
    rp=pq.ParquetFile(response_out); sp=pq.ParquetFile(source)
    if rp.metadata.num_rows!=expected_rows or sp.metadata.num_rows!=expected_rows:
        raise ValueError('source/Responses row count mismatch')
    if {LEGACY,RESP,DEC,PROB}&set(sp.schema_arrow.names) or rp.schema_arrow.names!=[*sp.schema_arrow.names,LEGACY]:
        raise ValueError('unexpected base or Responses schema')
    rmeta=rp.schema_arrow.metadata or {}
    rcfg=json.loads(rmeta[b'memebench.comment_bot'])
    if rcfg['source_sha256']!=source_sha or rcfg['pending']!=0:
        raise ValueError('Responses stage not fully validated')
    if not pa.types.is_boolean(rp.schema_arrow.field(LEGACY).type):
        raise ValueError('Responses field is not Boolean')
    meta={**meta,'responses_parquet_sha256':filehash(response_out),'responses_provenance':rcfg}
    md=dict(sp.schema_arrow.metadata or {})
    md[b'memebench.comment_bot.response']=wire(rcfg)
    md[b'memebench.comment_bot.decision']=wire(meta)
    schema=sp.schema_arrow.append(pa.field(RESP,pa.bool_())).append(pa.field(DEC,pa.bool_())).append(pa.field(PROB,pa.float64())).with_metadata(md)
    out.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if sp.num_row_groups!=rp.num_row_groups:raise ValueError('Responses row-group layout changed')
    seen=rpos=dpos=unresolved=compared=agreed=0
    with tempfile.TemporaryDirectory(dir=out.parent) as d:
        tmp=Path(d)/'replies.parquet'
        with pq.ParquetWriter(tmp,schema,compression='zstd') as writer:
            for i in range(sp.num_row_groups):
                s=sp.read_row_group(i)
                r=rp.read_row_group(i)
                if not s.equals(r.drop([LEGACY]),check_metadata=False) or r[LEGACY].null_count:
                    raise ValueError(f'Base rows differ or Responses nulls in group {i}')
                pairs=[labels[x] for x in s['text'].to_pylist()]
                dl=pa.array([b for b,p in pairs],type=pa.bool_())
                pl=pa.array([p for b,p in pairs],type=pa.float64())
                rl=r[LEGACY]
                seen+=len(s);rpos+=pc.sum(rl).as_py() or 0;dpos+=pc.sum(dl).as_py() or 0
                unresolved+=dl.null_count;compared+=len(s)-dl.null_count;agreed+=pc.sum(pc.equal(rl,dl)).as_py() or 0
                writer.write_table(s.append_column(RESP,rl).append_column(DEC,dl).append_column(PROB,pl).replace_schema_metadata(md))
        staged=pq.ParquetFile(tmp)
        if staged.metadata.num_rows!=expected_rows or seen!=expected_rows or staged.num_row_groups!=sp.num_row_groups:
            raise ValueError('staged shape mismatch')
        for i in range(sp.num_row_groups):
            t=staged.read_row_group(i)
            s=sp.read_row_group(i)
            if not s.equals(t.drop([RESP,DEC,PROB]),check_metadata=False):
                raise ValueError('materialized base data changed')
            if not t[RESP].equals(rp.read_row_group(i,columns=[LEGACY])[LEGACY]) or list(zip(t[DEC].to_pylist(),t[PROB].to_pylist()))!=[labels[x] for x in s['text'].to_pylist()]:
                raise ValueError('materialized labels differ')
        if filehash(source)!=source_sha or filehash(response_out)!=meta['responses_parquet_sha256']:
            raise ValueError('inputs changed during staging')
        os.link(tmp,out)
    return {'rows':seen,'response_bot_rows':rpos,'decision_bot_rows':dpos,'decision_unknown_rows':unresolved,'paired_rows':compared,'agreements':agreed,'output_sha256':filehash(out),**meta}

def stage_decision(source,out,labels,meta,source_sha,expected_rows):
    if out.exists() or out.resolve()==source.resolve() or filehash(source)!=source_sha:
        raise ValueError('Decision output or source fingerprint invalid')
    sp=pq.ParquetFile(source)
    if sp.metadata.num_rows!=expected_rows or {LEGACY,RESP,DEC,PROB}&set(sp.schema_arrow.names):
        raise ValueError('unexpected initial reply schema')
    md=dict(sp.schema_arrow.metadata or {})
    md[b'memebench.comment_bot.decision']=wire(meta)
    schema=sp.schema_arrow.append(pa.field(DEC,pa.bool_())).append(pa.field(PROB,pa.float64())).with_metadata(md)
    out.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    seen=bot=unknown=0
    with tempfile.TemporaryDirectory(dir=out.parent) as d:
        temporary=Path(d)/'replies.parquet'
        with pq.ParquetWriter(temporary,schema,compression='zstd') as w:
            for i in range(sp.num_row_groups):
                s=sp.read_row_group(i)
                pairs=[labels[t] for t in s['text'].to_pylist()]
                b=pa.array([x[0] for x in pairs],type=pa.bool_())
                p=pa.array([x[1] for x in pairs],type=pa.float64())
                seen+=len(s); bot+=pc.sum(b).as_py() or 0; unknown+=b.null_count
                w.write_table(s.append_column(DEC,b).append_column(PROB,p).replace_schema_metadata(md))
        op=pq.ParquetFile(temporary)
        if seen!=expected_rows or op.metadata.num_rows!=seen or op.num_row_groups!=sp.num_row_groups or filehash(source)!=source_sha:
            raise ValueError('Decision stage shape or input mismatch')
        for i in range(sp.num_row_groups):
            old=sp.read_row_group(i); new=op.read_row_group(i)
            if not old.equals(new.drop([DEC,PROB]),check_metadata=False):
                raise ValueError('Decision staging changed base rows')
            if list(zip(new[DEC].to_pylist(),new[PROB].to_pylist()))!=[labels[t] for t in old['text'].to_pylist()]:
                raise ValueError('Decision staging changed labels or scores')
        os.link(temporary,out)
    return {**meta,'rows':seen,'decision_bot_rows':bot,'decision_unknown_rows':unknown,'output_sha256':filehash(out)}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True,help='original byte-identical replies source')
    parser.add_argument('--text-index',type=Path,required=True)
    parser.add_argument('--decisions-state',type=Path,required=True,help='choice.sqlite')
    parser.add_argument('--responses-parquet',type=Path,help='complete offline Responses staging output; omit to stage Decisions only')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    os.umask(0o077)
    with closing(ro(args.decisions_state)) as db:
        cfg=json.loads(db.execute('select j from config').fetchone()[0])
    source_sha,total,rows=cfg['source_sha256'],cfg['distinct'],cfg['rows']
    labels,meta=load_choices(args.text_index,args.decisions_state,source_sha,total,rows)
    if meta['unresolved_texts'].get('missing',0):
        raise ValueError('unexpected absent output must be reconciled first')
    if args.responses_parquet:
        report=materialize(args.source,args.responses_parquet,args.output,labels,meta,source_sha,rows)
    else:
        report=stage_decision(args.source,args.output,labels,meta,source_sha,rows)
    print(json.dumps(report))
if __name__=='__main__':main()
