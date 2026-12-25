#!/usr/bin/env python3
"""Publish an immutable examples release with point-in-time initial metadata.

The versioned Parquet is the input, not an auxiliary per-cohort identity file.
Build offline from verified historical receipts; retain every V1 row/group/value.
The raw receipt collection is never a participant input.
"""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import os
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from merge_launch_identity_supplement import raw_identity, ordering, display, require, set_digest

FIELD = "initial_token_metadata"
TYPE = pa.struct([
    ("launch_timestamp", pa.timestamp("ms", tz="UTC")),
    ("launch_block_id", pa.int64()), ("launch_tx_id", pa.string()),
    ("creator_address", pa.string()), ("pumpfun_pool_address", pa.string()),
    ("name",pa.string()),("symbol",pa.string()),("uri",pa.string()),
    ("identity_receipt_sha256",pa.string()),
    ("order_trigger_tx_id",pa.string()),("order_block_receipt_sha256",pa.string()),
    ("order_launch_index",pa.int64()),("order_trigger_index",pa.int64()),
])
LAUNCH_FIELDS = [x.name for x in TYPE][:5]

def digest(path):
    with open(path,"rb") as f:return sha256_file(f)
def sha256_file(f):
    h=sha256()
    for block in iter(lambda:f.read(8*1024*1024),b""): h.update(block)
    return h.hexdigest()

def load_attestations(shared, prior, recovered, receipts):
    base=json.loads(prior.read_text()); new=json.loads(recovered.read_text())
    for doc in (base,new):
        require(doc["schema"]=="memebench-launch-identity-supplement-v1","unknown proof schema")
        require(doc["source"]["original_launches_sha256"]==digest(shared/"launches/launches.parquet") and
                doc["source"]["original_tokens_sha256"]==digest(shared/"tokens/tokens.parquet"),"release proof source mismatch")
    require(new["source"]["existing_proof_sha256"]==digest(prior),"wrong preceding proof")
    combined={r["token_address"]:r for r in base["records"]}
    require(len(combined)==len(base["records"]),"duplicate previous proof")
    hashes={}
    for row in new["records"]:
        file=receipts/(row["launch_tx_id"]+".json")
        hashes[file.name]=digest(file)
        require(hashes[file.name]==row["transaction_receipt_sha256"],"new receipt digest mismatch")
        rec=raw_identity(row,json.loads(file.read_text()))
        require((display(rec["name"]),display(rec["symbol"]),rec["uri"])==(row["name"],row["symbol"],row["uri"]),"original Create payload differs")
        rec["transaction_receipt_sha256"]=hashes[file.name]
        triggers=row.get("identity_same_slot_later_tx_ids",[])
        if triggers:
            block=receipts/f"block-{rec['launch_block_id']}.json"
            hashes[block.name]=digest(block)
            proof=row["ordering_proof"]
            require(hashes[block.name]==proof["block_receipt_sha256"],"order receipt mismatch")
            require(len(triggers)==1,"unexpected multiple trigger orders")
            actual=ordering(rec,{"signal_block":rec["launch_block_id"],"buy_tx":triggers[0]},json.loads(block.read_text()))
            require(actual=={k:v for k,v in proof.items() if k!="block_receipt_sha256"},"order differs")
            rec.update(identity_same_slot_later_tx_ids=triggers,ordering_proof=proof)
        require(rec["token_address"] not in combined,"overlapping proof requires a separately reviewed merge")
        combined[rec["token_address"]]=rec
    require(set_digest(hashes)==new["source"]["receipt_set_sha256"],"new receipt set mismatch")
    return combined, {
        "prior_attestations_sha256": digest(prior),"recovered_collection_sha256":digest(recovered),
        "recovered_receipt_set_sha256":set_digest(hashes),"verified_unique":len(combined),
        "pump_idl_commit":new["source"]["pump_idl_commit"],"pump_idl_sha256":new["source"]["pump_idl_sha256"],
        "launches_sha256":new["source"]["original_launches_sha256"],"tokens_sha256":new["source"]["original_tokens_sha256"],
    }

def launch_table(shared, proofs):
    launches=pq.read_table(shared/"launches/launches.parquet",columns=["token_address",*LAUNCH_FIELDS]).to_pylist()
    tokens=pq.read_table(shared/"tokens/tokens.parquet",columns=["token_address","identity_source","identity_launch_tx_id","name","symbol"]).to_pylist()
    original={x["token_address"]:x for x in tokens if x["identity_source"]=="launch_tx"}
    require(len({x["token_address"] for x in launches})==len(launches),"ambiguous launch mint")
    seen=set(); data=[]
    for launch in launches:
        mint=launch["token_address"]
        proof=proofs.get(mint)
        if proof:
            require((proof["launch_tx_id"],proof["launch_block_id"])==(launch["launch_tx_id"],launch["launch_block_id"]),"proof not bound to launch")
            seen.add(mint)
            if mint in original:
                old=original[mint]
                require((old["identity_launch_tx_id"],old["name"],old["symbol"])==(proof["launch_tx_id"],proof["name"],proof["symbol"]),"original attestation conflict")
            launch.update({k:proof[k] for k in ("name","symbol","uri","transaction_receipt_sha256")})
            launch["identity_receipt_sha256"]=launch.pop("transaction_receipt_sha256")
            orders=proof.get("identity_same_slot_later_tx_ids") or []
            if orders:
                require(len(orders)==1,"unexpected multiple trigger orders")
                order=proof["ordering_proof"]
                require(order["slot"]==launch["launch_block_id"] and order["launch_index"]<order["trigger_index"],"unverified block order")
                launch.update(order_trigger_tx_id=orders[0],order_block_receipt_sha256=order["block_receipt_sha256"],
                              order_launch_index=order["launch_index"],order_trigger_index=order["trigger_index"])
        data.append(launch)
    require(seen==set(proofs) and set(original)<=seen,"missing attested mint")
    return pa.Table.from_pylist(data,schema=pa.schema([("token_address",pa.string()),*TYPE])),len(original)

def attach(page, launches):
    row=pc.take(launches,pc.index_in(page["token_address"],value_set=launches["token_address"]))
    time_ok=pc.less_equal(row["launch_timestamp"],page["first_buy_timestamp"])
    older=pc.less(row["launch_block_id"],page["first_buy_block_id"])
    same=pc.equal(row["launch_block_id"],page["first_buy_block_id"])
    tx=pc.struct_field(page["first_trade"],"transaction_id")
    ordered=pc.and_kleene(same,pc.and_kleene(pc.equal(row["order_trigger_tx_id"],tx),pc.not_equal(row["launch_tx_id"],tx)))
    legal=pc.fill_null(pc.and_kleene(time_ok,pc.or_kleene(older,ordered)),False)
    fields=[]
    for field in TYPE:
        keep=legal
        if field.name.startswith("order_"):keep=pc.fill_null(pc.and_kleene(legal,ordered),False)
        fields.append(pc.if_else(keep,row[field.name],pa.scalar(None,type=field.type)).combine_chunks())
    meta=pa.StructArray.from_arrays(fields,fields=list(TYPE),mask=pc.invert(legal).combine_chunks())
    pairs=pc.and_kleene(pc.is_valid(meta.field("name")),pc.is_valid(meta.field("symbol")))
    paper=page["is_paper_sample"]
    counts={"rows":len(page),"launch":pc.sum(pc.cast(legal,pa.int64())).as_py() or 0,
            "pair":pc.sum(pc.cast(pairs,pa.int64())).as_py() or 0,
            "paper":pc.sum(pc.cast(paper,pa.int64())).as_py() or 0,
            "paper_pair":pc.sum(pc.cast(pc.and_kleene(paper,pairs),pa.int64())).as_py() or 0,
            "paper_launch":pc.sum(pc.cast(pc.and_kleene(paper,legal),pa.int64())).as_py() or 0}
    return meta,counts

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--shared",type=Path,required=True);p.add_argument("--prior",type=Path,required=True)
    p.add_argument("--recovered",type=Path,required=True);p.add_argument("--receipts",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True);a=p.parse_args()
    os.umask(0o077)
    require(not a.output.exists() and not a.manifest.exists(),"refuse replacing an existing release")
    proofs,source=load_attestations(a.shared,a.prior,a.recovered,a.receipts)
    launches,prior_count=launch_table(a.shared,proofs)
    print(json.dumps({"verified_launch_identities":len(proofs),"original_token_attestations":prior_count},sort_keys=True),flush=True)
    source.update(original_examples_sha256=digest(a.input),builder_sha256=digest(__file__),
                  identity_policy="examples-verified-initial-creation-v2")
    f=pq.ParquetFile(a.input); schema=f.schema_arrow
    require(FIELD not in schema.names,"expected V1 source")
    md=dict(schema.metadata or {});md[b"copy_trading_release"]=b"wallet-coin-min16-roi-v2"
    md[b"initial_metadata_provenance"]=json.dumps(source,sort_keys=True,separators=(",",":")).encode()
    schema=schema.append(pa.field(FIELD,TYPE)).with_metadata(md)
    stage=a.output.with_suffix(".parquet.partial")
    require(not stage.exists(),"incomplete prior build needs review")
    totals={}
    with pq.ParquetWriter(stage,schema,compression="zstd",compression_level=3) as out:
        for g in range(f.num_row_groups):
            page=f.read_row_group(g)
            values,counts=attach(page,launches)
            for key,value in counts.items():totals[key]=totals.get(key,0)+value
            out.write_table(page.append_column(FIELD,values).replace_schema_metadata(md),row_group_size=len(page))
            if g%50==0:print(f"build row group {g+1}/{f.num_row_groups} rows {totals['rows']}",flush=True)
    v2=pq.ParquetFile(stage)
    require(v2.num_row_groups==f.num_row_groups and v2.metadata.num_rows==f.metadata.num_rows,"row-group/count drift")
    for g in range(f.num_row_groups):
        old=f.read_row_group(g);new=v2.read_row_group(g,columns=old.schema.names)
        require(old.equals(new,check_metadata=False),f"original field changed in row group {g}")
        if g%100==0:print(f"verified original group {g+1}/{f.num_row_groups}",flush=True)
    source.update(output_sha256=digest(stage),output_bytes=stage.stat().st_size,
                  row_groups=v2.num_row_groups,coverage=totals,original_values_verified=True)
    stage.replace(a.output)
    a.manifest.write_text(json.dumps(source,sort_keys=True,indent=2)+"\n")
    print(json.dumps(source,sort_keys=True,indent=2),flush=True)
if __name__=="__main__":main()
