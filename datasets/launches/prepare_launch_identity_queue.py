#!/usr/bin/env python3
"""Prepare a private, strict roster-bound queue for offline launch enrichment.

Never run inside any participant. Read only the issued roster coordinates,
first-buy transaction and immutable launch/identity metadata; no labels.
"""
import argparse
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import pyarrow.parquet as pq

def digest(path):return sha256(Path(path).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--roster",required=True,type=Path)
    p.add_argument("--dataset-root",type=Path,default=Path("datasets"))
    p.add_argument("--examples",type=Path,default=Path("datasets/tasks/copy_trading/examples.parquet"))
    p.add_argument("--existing-supplement",type=Path)
    p.add_argument("--prior-proof-sha256",help="optional exact preceding verified receipt artifact digest")
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--max-unique",type=int,required=True,help="explicitly approved upper bound")
    a=p.parse_args();os.umask(0o077)
    doc=json.loads(a.roster.read_text())
    modeling="ordered_identity_sha256" in doc
    roster_hash=doc["ordered_identity_sha256" if modeling else "queue_sha256"]
    ordinal="ordinal" if modeling else "item"
    group=defaultdict(list);selected=[None]*doc["size"]
    if len(doc["cases"])!=len(selected):raise ValueError("roster size mismatch")
    for c in doc["cases"]:group[c["row_group"]].append(c)
    with pq.ParquetFile(a.examples) as file:
        for g,cs in group.items():
            tab=file.read_row_group(g,columns=["sample_id","token_address","first_trade","first_buy_timestamp","first_buy_block_id"],use_threads=False)
            for c,x in zip(cs,tab.take([c["offset"] for c in cs]).to_pylist(),strict=True):
                expected=sha256(x["sample_id"]).hexdigest() if modeling else x["sample_id"].hex()
                if expected!=c["opaque_id_sha256" if modeling else "sample_id"]:raise ValueError("roster/sample mismatch")
                selected[c[ordinal]-1]=x
    if len({x["sample_id"] for x in selected})!=len(selected):raise ValueError("duplicate roster identity")
    order=b"".join(x["sample_id"] for x in selected) if modeling else "".join(x["sample_id"].hex()+"\n" for x in selected).encode()
    if sha256(order).hexdigest()!=roster_hash:raise ValueError("ordered roster mismatch")
    tokens_path=a.dataset_root/"tokens/tokens.parquet";launches_path=a.dataset_root/"launches/launches.parquet"
    tokens={r["token_address"]:r for r in pq.read_table(tokens_path,columns=["token_address","identity_source","identity_launch_tx_id","identity_same_slot_later_tx_ids"]).to_pylist()}
    launch_rows=pq.read_table(launches_path,columns=["token_address","launch_tx_id","launch_timestamp","launch_block_id"]).to_pylist()
    launches={r["token_address"]:r for r in launch_rows}
    if len(launches)!=len(launch_rows):raise ValueError("ambiguous launch mint")
    supplementary={}
    if a.existing_supplement:
        obj=json.loads(a.existing_supplement.read_text())
        if obj["schema"]!="memebench-launch-identity-supplement-v1":raise ValueError("unknown prior supplement")
        if obj["source"]["original_launches_sha256"]!=digest(launches_path) or obj["source"]["original_tokens_sha256"]!=digest(tokens_path):
            raise ValueError("prior supplement belongs to different original release")
        supplementary={(r["token_address"],r["launch_tx_id"],r["launch_block_id"]):r for r in obj["records"]}
        if len(supplementary)!=len(obj["records"]):raise ValueError("duplicate supplement record")
    records={}
    for n,x in enumerate(selected,1):
        mint=x["token_address"];t=tokens[mint];l=launches[mint]
        key=(mint,l["launch_tx_id"],l["launch_block_id"]);extra=supplementary.get(key)
        verified=t["identity_source"]=="launch_tx" and t["identity_launch_tx_id"]==l["launch_tx_id"]
        verified=verified or extra is not None
        time=x["first_buy_timestamp"];time=datetime.fromisoformat(time) if isinstance(time,str) else time
        same_block=x["first_buy_block_id"]==l["launch_block_id"]
        buy_tx=x["first_trade"]["transaction_id"] if same_block else None
        orders=(t["identity_same_slot_later_tx_ids"] or []) if verified and t["identity_source"]=="launch_tx" else []
        if extra:orders+=extra.get("identity_same_slot_later_tx_ids",[])
        need_order=same_block and buy_tx!=l["launch_tx_id"] and buy_tx not in orders
        if verified and not need_order:continue
        sig=l["launch_tx_id"]
        rec=records.setdefault(sig,{"token_address":mint,"launch_tx_id":sig,"launch_block_id":l["launch_block_id"],
            "launch_timestamp":l["launch_timestamp"].isoformat(),"cases":[]})
        if rec["token_address"]!=mint or rec["launch_block_id"]!=l["launch_block_id"]:raise ValueError("ambiguous launch transaction")
        rec["cases"].append({"ordinal":n,"signal_time":time.isoformat(),"signal_block":x["first_buy_block_id"],
            "strict_prior":l["launch_timestamp"]<time and l["launch_block_id"]<x["first_buy_block_id"],
            "same_block":same_block,"same_time":l["launch_timestamp"]==time,**({"buy_tx":buy_tx} if same_block else {})})
    if len(records)>a.max_unique:raise ValueError(f"{len(records)} unique creates exceeds approved bound {a.max_unique}")
    prior=a.prior_proof_sha256 or (digest(a.existing_supplement) if a.existing_supplement else digest(tokens_path))
    out={"schema":"memebench-launch-identity-recovery-v1","ordered_roster_sha256":roster_hash,
         "source_roster_document_sha256":digest(a.roster),"seed":doc["seed"],"size":doc["size"],
         "cutoff":doc.get("cutoff"),"tokens_sha256":digest(tokens_path),"launches_sha256":digest(launches_path),
         "existing_proof_sha256":prior,"entries":list(records.values())}
    # Queue is deliberately kept private; it includes exact ordered cases and
    # same-slot trigger signatures for the trusted offline verifier only.
    with a.output.open("x") as f:json.dump(out,f,indent=2);f.write("\n")
    print(f"{len(records)} unique original launches / {sum(len(x['cases']) for x in records.values())} roster rows; queue SHA256 {digest(a.output)}")
if __name__=="__main__":main()
