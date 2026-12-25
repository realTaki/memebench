#!/usr/bin/env python3
"""Offline merge of earlier and newly verified original Create proofs.

Public artifact contains chain creation metadata and proof commitments only.
Raw selective RPC receipts, ordered sample IDs, and labels remain private.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import pyarrow.parquet as pq
from fetch_launch_identity_supplement import (
    IDL_COMMIT, IDL_SHA256, PUMP_PROGRAM, DISCRIMINATORS, verify_create,
    decode_create, ordering, b58, display, digest, require,
)

def raw_identity(entry,receipt):
    """Verify exactly once with common checker, retain raw-v1 identity display."""
    result=verify_create(entry,receipt)
    extra=receipt.get("loadedAddresses") or {}
    keys=receipt["accountKeys"]+extra.get("writable",[])+extra.get("readonly",[])
    found=[]
    for i in receipt["instructions"]+[i for g in receipt.get("innerInstructions") or [] for i in g["instructions"]]:
        if keys[i["programIdIndex"]]!=PUMP_PROGRAM:continue
        payload=b58(i["data"]);kind=DISCRIMINATORS.get(payload[:8])
        if kind and keys[i["accounts"][0]]==entry["token_address"]:found.append(decode_create(payload[8:],kind))
    require(len(found)==1,"ambiguous raw original identity")
    name,symbol,uri=found[0]
    require((display(name),display(symbol))==(result["name"],result["symbol"]),"display verification mismatch")
    result.update(name=name,symbol=symbol)
    return result

def set_digest(records):
    return sha256(json.dumps(records,sort_keys=True).encode()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prior-evidence",type=Path,required=True)
    p.add_argument("--new-collection",type=Path,required=True)
    p.add_argument("--new-receipts",type=Path,required=True)
    p.add_argument("--dataset-root",type=Path,default=Path("datasets"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();os.umask(0o077)
    tokens_path=a.dataset_root/"tokens/tokens.parquet";launches_path=a.dataset_root/"launches/launches.parquet"
    tokens=pq.read_table(tokens_path,columns=["token_address","name","symbol","identity_source","identity_launch_tx_id"])
    require((tokens.schema.metadata or {}).get(b"memebench_identity_encoding")==b"raw-v1","unexpected existing identity encoding")
    canonical={x["token_address"]:x for x in tokens.to_pylist() if x["identity_source"]=="launch_tx"}
    launches={x["token_address"]:x for x in pq.read_table(launches_path,columns=["token_address","launch_tx_id","launch_block_id"]).to_pylist()}
    prior=a.prior_evidence
    old=json.loads((prior/"manifest.json").read_text());new=json.loads(a.new_collection.read_text())
    require(new["schema"]=="memebench-launch-identity-supplement-v1","unknown collection")
    require(new["source"]["original_tokens_sha256"]==digest(tokens_path)
            and new["source"]["original_launches_sha256"]==digest(launches_path),"original input release changed")
    require(old["idl"]["sha256"]==IDL_SHA256 and old["idl"]["sha"]==IDL_COMMIT,"prior official IDL mismatch")
    for fn,sha in old["sha256"].items():require(digest(prior/fn)==sha,"prior proof artifact changed: "+fn)
    old_rows=pq.read_table(prior/"verified.parquet").to_pylist()
    orders={r["token_address"]:r for r in pq.read_table(prior/"ordering.parquet").to_pylist()}
    require(len(old_rows)==len(canonical)==old["verified"],"prior coverage inconsistent with original tokens")
    combined={};prior_hashes={};recovered_hashes={}
    def insert(row):
        mint=row["token_address"];l=launches[mint]
        require((row["launch_tx_id"],row["launch_block_id"])==(l["launch_tx_id"],l["launch_block_id"]),"source launch mismatch")
        require(mint not in combined,"duplicate/conflicting identity mint")
        combined[mint]=row
    for entry in old_rows:
        mint=entry["token_address"];expected=canonical[mint];sig=entry["launch_tx_id"]
        file=prior/"receipts"/(sig+".json")
        receipt=json.loads(file.read_text());rec=raw_identity(entry,receipt)
        require((rec["name"],rec["symbol"],sig)==(entry["name"],entry["symbol"],expected["identity_launch_tx_id"])
            and (rec["name"],rec["symbol"])==(expected["name"],expected["symbol"]),"existing raw identity would change")
        prior_hashes[file.name]=digest(file);rec["transaction_receipt_sha256"]=prior_hashes[file.name]
        if mint in orders:
            order=orders[mint]
            require(order["launch_tx_id"]==sig and order["launch_block_id"]==rec["launch_block_id"],"prior ordering bind mismatch")
            block=prior/"receipts"/f"block-{rec['launch_block_id']}.json";b=json.loads(block.read_text())
            prior_hashes[block.name]=digest(block)
            for trig in order["identity_same_slot_later_tx_ids"]:
                proof=ordering(rec,{"signal_block":rec["launch_block_id"],"buy_tx":trig},b)
                rec["identity_same_slot_later_tx_ids"].append(trig)
                rec["ordering_proof"]={**proof,"block_receipt_sha256":prior_hashes[block.name]}
        rec["evidence_origin"]="existing-finalized-receipt";insert(rec)
    require(set_digest(prior_hashes)==old["receipt_set_sha256"],"prior selective receipt set changed")
    for ent in new["records"]:
        file=a.new_receipts/(ent["launch_tx_id"]+".json")
        require(digest(file)==ent["transaction_receipt_sha256"],"new selective receipt changed")
        rec=raw_identity(ent,json.loads(file.read_text()))
        require((display(rec["name"]),display(rec["symbol"]),rec["uri"])==(ent["name"],ent["symbol"],ent["uri"]),
                "recovered raw identity disagrees with collected verified display")
        rec["transaction_receipt_sha256"]=digest(file);recovered_hashes[file.name]=digest(file)
        if ent["identity_same_slot_later_tx_ids"]:
            block=a.new_receipts/f"block-{rec['launch_block_id']}.json";b=json.loads(block.read_text())
            require(digest(block)==ent["ordering_proof"]["block_receipt_sha256"],"new ordering proof changed")
            recovered_hashes[block.name]=digest(block)
            for trig in ent["identity_same_slot_later_tx_ids"]:
                proof=ordering(rec,{"signal_block":rec["launch_block_id"],"buy_tx":trig},b)
                require(proof=={k:v for k,v in ent["ordering_proof"].items() if k!="block_receipt_sha256"},"recovered block ordering mismatch")
                rec["identity_same_slot_later_tx_ids"].append(trig)
                rec["ordering_proof"]={**proof,"block_receipt_sha256":digest(block)}
        rec["evidence_origin"]="recovered-finalized-receipt";insert(rec)
    require(set_digest(recovered_hashes)==new["source"]["receipt_set_sha256"],"new selective receipt set changed")
    entries=sorted(combined.values(),key=lambda x:(x["token_address"],x["launch_tx_id"]))
    source={**new["source"],"identity_encoding":"raw-v1","prior_manifest_sha256":digest(prior/"manifest.json"),
            "prior_proof_sha256":digest(prior/"verified.parquet"),"prior_receipt_set_sha256":set_digest(prior_hashes),
            "recovered_collection_sha256":digest(a.new_collection),"merge_source_sha256":digest(__file__),
            "queue_preparation_source_sha256":digest(Path(__file__).with_name("prepare_launch_identity_queue.py")),
            "existing_verified_unique":len(old_rows),"recovered_verified_unique":len(new["records"]),
            "total_verified_unique":len(entries),"original_uri_present":sum(x["uri"] is not None for x in entries),
            "note":"Raw UTF-8 original Create pair (JSON escaped; renderer escapes directional/control characters), verified original URI parameter only. Existing and recovered receipt provenance separately committed. No later snapshots, off-chain fetch, labels, sample IDs, wallet addresses, or raw transaction receipts."}
    # ASCII escape retains the exact raw UTF-8 strings through JSON parsing,
    # avoiding raw bidi/control characters in Git and the public artifact.
    temporary=a.output.with_suffix(a.output.suffix+".tmp")
    temporary.write_text(json.dumps({"schema":"memebench-launch-identity-supplement-v1","source":source,"records":entries},ensure_ascii=True,allow_nan=False,indent=2)+"\n")
    temporary.replace(a.output)
    print(json.dumps({"prior":len(old_rows),"recovered":len(new["records"]),"union":len(entries),
            "raw_existing_pair_equal":len(old_rows),"verified_ordering_records":sum(bool(x["identity_same_slot_later_tx_ids"]) for x in entries),
            "uri_present":source["original_uri_present"],"sha256":digest(a.output)},indent=2))
if __name__=="__main__":main()
