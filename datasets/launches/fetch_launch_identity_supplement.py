#!/usr/bin/env python3
"""Bounded, offline-preparation recovery of original Pump Create identity.

No participant queries, current catalog snapshots, paid RPC, or raw receipts
in the published supplement. The private queue lists only approved roster mints.
Use --offline to reproduce the supplement from already collected private proofs.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import email.utils
from hashlib import sha256
import json
import os
from pathlib import Path
import time
import unicodedata as ud
import urllib.error
import urllib.request

PUMP_PROGRAM="6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
IDL_COMMIT="e244b35ba70864c029411e81ed1bbd4dee4d2926"
IDL_SHA256="a6c28543705f154d55215f6b12ecebdd1208bde6b68ea3b0dd30021b522a09c7"
DISCRIMINATORS={sha256(("global:"+kind).encode()).digest()[:8]:kind for kind in ("create","create_v2")}
ENDPOINT="https://api.mainnet.solana.com"
DELTA=1.07
ALPHABET="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def require(condition,message):
    if not condition:raise ValueError(message)

def digest(path):return sha256(Path(path).read_bytes()).hexdigest()

def b58(value):
    require(isinstance(value,str) and len(value)<2000,"invalid base58 length")
    n=0
    for c in value:n=n*58+ALPHABET.index(c)
    return b"\0"*(len(value)-len(value.lstrip("1")))+n.to_bytes((n.bit_length()+7)//8,"big")

def display(value):
    # Same visible-character policy as the original launch-identity builder.
    text="".join(c if c in "\u200d\u200c" or ud.category(c)[0]!="C" else " " if c.isspace() else "" for c in value).strip()
    return text if any(ud.category(c)[0] in "LSNP" and c not in "\u115f\u1160\u3164\uffa0\u2800" for c in text) else None

def decode_create(payload,kind):
    vals=[]
    for _ in range(3):
        require(len(payload)>=4,"truncated string length")
        n=int.from_bytes(payload[:4],"little")
        require(n+4<=len(payload),"truncated create string")
        vals.append(payload[4:n+4].decode("utf-8","strict"));payload=payload[n+4:]
    # 2024/early-2025 legacy Create predates creator pubkey.
    if kind=="create":require(len(payload) in (0,32),"unexpected create tail")
    else:require(len(payload) in (33,34,42,43) and payload[32] in (0,1)
                 and (len(payload)<34 or payload[33] in (0,1))
                 and (len(payload)<43 or payload[-1] in (0,1)),"unexpected create_v2 tail")
    return vals

def verify_create(entry,receipt):
    mint,sig=entry["token_address"],entry["launch_tx_id"]
    require(len(b58(mint))==32 and len(b58(sig))==64,"bad mint or transaction signature")
    require(receipt["signatures"][0]==sig and receipt["slot"]==entry["launch_block_id"] and receipt["err"] is None,
            "failed or mismatched original launch transaction")
    require(len(set(receipt["signatures"]))==len(receipt["signatures"]),"duplicate transaction signature")
    extra=receipt.get("loadedAddresses") or {}
    keys=receipt["accountKeys"]+extra.get("writable",[])+extra.get("readonly",[])
    def key(i):
        require(type(i) is int and 0<=i<len(keys),"invalid transaction account index")
        return keys[i]
    found=[]
    instructions=[(i,True) for i in receipt["instructions"]]
    instructions += [(i,False) for group in (receipt.get("innerInstructions") or []) for i in group["instructions"]]
    for instruction,direct in instructions:
        if key(instruction["programIdIndex"])!=PUMP_PROGRAM:continue
        payload=b58(instruction["data"]);kind=DISCRIMINATORS.get(payload[:8])
        if kind is None or key(instruction["accounts"][0])!=mint:continue
        found.append((kind,direct,decode_create(payload[8:],kind)))
    require(len(found)==1,"missing or ambiguous successful original Pump Create")
    kind,direct,(name,symbol,uri)=found[0]
    # The original URI string is historical; never dereference it to obtain
    # possibly mutable or future content. Withhold control-bearing URI strings.
    uri=uri if uri and not any(ud.category(c)[0]=="C" for c in uri) else None
    return {"token_address":mint,"launch_tx_id":sig,"launch_block_id":entry["launch_block_id"],
            "name":display(name),"symbol":display(symbol),"uri":uri,
            "create_instruction":kind,"direct_invocation":direct,
            "identity_same_slot_later_tx_ids":[]}

def ordering(entry,case,receipt):
    require(receipt["slot"]==entry["launch_block_id"]==case["signal_block"],"wrong same-block ordering slot")
    seq=receipt["signatures"];a,b=entry["launch_tx_id"],case["buy_tx"]
    require(a!=b and seq.count(a)==seq.count(b)==1 and seq.index(a)<seq.index(b),"creation does not precede trigger")
    return dict(slot=receipt["slot"],blockhash=receipt["blockhash"],
                launch_index=seq.index(a),trigger_index=seq.index(b))

def atomic(path,obj):
    path=Path(path);temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+"\n")
    temp.replace(path)

class PublicRPC:
    def __init__(self,receipts):
        self.last=0;self.requests=0;self.empty=0;self.stopped=None;self.log=receipts/"requests.jsonl"
    def query(self,method,params):
        if self.stopped:return None
        for attempt in range(2):
            time.sleep(max(0,DELTA-(time.monotonic()-self.last)));self.last=time.monotonic()
            self.requests+=1;request_id=self.requests
            payload=json.dumps({"jsonrpc":"2.0","id":request_id,"method":method,"params":params}).encode()
            status="unknown"
            try:
                with urllib.request.urlopen(urllib.request.Request(ENDPOINT,data=payload,
                    headers={"Content-Type":"application/json","User-Agent":"MemeBench historical launch verification"}),timeout=15) as res:
                    obj=json.load(res)
                require(obj.get("id")==request_id,"RPC response id differs")
                code=obj.get("error",{}).get("code")
                if code in (429,403):raise urllib.error.HTTPError(ENDPOINT,code,"public RPC limit",{},None)
                if obj.get("result") is not None:
                    status="ok";self.empty=0;return obj["result"]
                status=str(code or "null");self.empty+=1
                if self.empty>=4:self.stopped="four consecutive unavailable historical responses"
                return None
            except urllib.error.HTTPError as e:
                status=str(e.code)
                if e.code==429:
                    if attempt:self.stopped="repeated HTTP 429";return None
                    retry=e.headers.get("Retry-After","30") if e.headers else "30"
                    try:wait=float(retry)
                    except ValueError:wait=email.utils.parsedate_to_datetime(retry).timestamp()-time.time()
                    if wait>120:self.stopped="public RPC asks longer cooldown";return None
                    time.sleep(max(10,wait));continue
                if 400<=e.code<500:self.stopped=f"HTTP {e.code} public RPC unavailable";return None
                time.sleep(3)
            except (TimeoutError,urllib.error.URLError) as e:
                status=type(e).__name__;time.sleep(3)
            finally:
                with self.log.open("a") as f:
                    f.write(json.dumps(dict(request=request_id,method=method,status=status,time=datetime.now(timezone.utc).isoformat()))+"\n")
        self.empty+=1
        if self.empty>=4:self.stopped="four consecutive unavailable historical responses"
        return None

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--queue",type=Path,required=True,help="private exact roster-derived queue")
    p.add_argument("--dataset-root",type=Path,default=Path("datasets"))
    p.add_argument("--receipt-dir",type=Path,required=True,help="private local selective transaction proofs")
    p.add_argument("--output",type=Path,required=True,help="small public-chain-field-only supplement")
    p.add_argument("--max-unique",type=int,default=117)
    p.add_argument("--offline",action="store_true")
    args=p.parse_args();os.umask(0o077)
    queue=json.loads(args.queue.read_text());entries=queue["entries"]
    require(queue["schema"]=="memebench-launch-identity-recovery-v1","unexpected prepared roster")
    require(len(entries)<=args.max_unique and len({e["launch_tx_id"] for e in entries})==len(entries)
            and len({e["token_address"] for e in entries})==len(entries),"invalid or over-budget request queue")
    # Verify that every requested mint, block and exact creation signature
    # matches the immutable mounted launch dataset before sending any request.
    import pyarrow.parquet as pq
    launch_path=args.dataset_root/"launches/launches.parquet";token_path=args.dataset_root/"tokens/tokens.parquet"
    require(digest(launch_path)==queue["launches_sha256"] and digest(token_path)==queue["tokens_sha256"],"original data changed")
    launch={r["token_address"]:r for r in pq.read_table(launch_path,columns=["token_address","launch_tx_id","launch_block_id"]).to_pylist()}
    for e in entries:
        expected=launch[e["token_address"]]
        require(expected["launch_tx_id"]==e["launch_tx_id"] and expected["launch_block_id"]==e["launch_block_id"]
                and len(b58(e["token_address"]))==32 and len(b58(e["launch_tx_id"]))==64,"queue differs from launch release")
    args.receipt_dir.mkdir(parents=True,exist_ok=True)
    rpc=PublicRPC(args.receipt_dir);records=[];failures=Counter();receipt_hashes={};order_count=0
    for ordinal,e in enumerate(entries,1):
        path=args.receipt_dir/(e["launch_tx_id"]+".json")
        if not path.exists() and not args.offline and not rpc.stopped:
            response=rpc.query("getTransaction",[e["launch_tx_id"],dict(encoding="json",commitment="finalized",maxSupportedTransactionVersion=0)])
            if response is not None:
                message=response["transaction"]["message"]
                atomic(path,dict(slot=response["slot"],signatures=response["transaction"]["signatures"],
                    err=response["meta"]["err"],accountKeys=message["accountKeys"],instructions=message["instructions"],
                    innerInstructions=response["meta"].get("innerInstructions"),loadedAddresses=response["meta"].get("loadedAddresses")))
        if rpc.stopped:print("STOP",rpc.stopped,flush=True)
        if not path.exists():
            failures["not_recovered"]+=1
            if rpc.stopped:break
            continue
        try:
            rec=verify_create(e,json.loads(path.read_text()))
            rec["transaction_receipt_sha256"]=digest(path);receipt_hashes[path.name]=digest(path)
        except (ValueError,TypeError,KeyError,IndexError,UnicodeError) as err:
            failures[str(err)]+=1;continue
        # Same-block creation may be disclosed only after proven earlier
        # finalized transaction ordering; this never broadens raw history.
        for case in e["cases"]:
            if not case["same_block"]:continue
            slot=case["signal_block"];blockpath=args.receipt_dir/f"block-{slot}.json"
            if not blockpath.exists() and not args.offline and not rpc.stopped:
                result=rpc.query("getBlock",[slot,dict(transactionDetails="signatures",rewards=False,
                    commitment="finalized",maxSupportedTransactionVersion=0)])
                if result is not None:atomic(blockpath,dict(slot=slot,signatures=result["signatures"],blockhash=result["blockhash"]))
            if blockpath.exists():
                try:
                    proof=ordering(e,case,json.loads(blockpath.read_text()))
                    rec["identity_same_slot_later_tx_ids"].append(case["buy_tx"])
                    rec["ordering_proof"]={**proof,"block_receipt_sha256":digest(blockpath)}
                    receipt_hashes[blockpath.name]=digest(blockpath);order_count+=1
                except (ValueError,KeyError,TypeError):failures["same_block_order_unverified"]+=1
        records.append(rec)
        if ordinal<=3 or ordinal%20==0:print(f"{ordinal}/{len(entries)} verified={len(records)} requests={rpc.requests}",flush=True)
        if rpc.stopped:break
    records.sort(key=lambda x:(x["token_address"],x["launch_tx_id"]))
    recovered={r["token_address"]:r for r in records}
    covered=sum(bool(recovered.get(e["token_address"],{}).get("name") and recovered[e["token_address"]].get("symbol")) for e in entries for c in e["cases"] if c["strict_prior"])
    source={"endpoint":ENDPOINT,"commitment":"finalized","method":"getTransaction, getBlock(signatures) only for same-block order",
        "pump_program":PUMP_PROGRAM,"pump_idl_commit":IDL_COMMIT,"pump_idl_sha256":IDL_SHA256,
        "collector_sha256":digest(Path(__file__)),"original_tokens_sha256":queue["tokens_sha256"],"original_launches_sha256":queue["launches_sha256"],
        "existing_proof_sha256":queue["existing_proof_sha256"],"ordered_roster_sha256":queue["ordered_roster_sha256"],
        "source_roster_document_sha256":queue["source_roster_document_sha256"],"queue_sha256":digest(args.queue),
        "receipt_set_sha256":sha256(json.dumps(receipt_hashes,sort_keys=True).encode()).hexdigest(),"requested_unique":len(entries),
        "verified_unique":len(records),"strict_prior_pairs_recovered":covered,"verified_same_block_order":order_count,
        "failures":dict(failures),"stop_reason":rpc.stopped,
        "note":"Original public Create display fields only. URI is original creation argument, never fetched. No snapshot, sample ID, wallet, outcome, or private transaction receipts included."}
    atomic(args.output,{"schema":"memebench-launch-identity-supplement-v1","source":source,"records":records})
    print(json.dumps({"requested":len(entries),"verified":len(records),"readable_pairs":sum(bool(r["name"] and r["symbol"]) for r in records),
         "strict_prior_pairs_recovered":covered,"same_block_order":order_count,"requests":rpc.requests,"stop_reason":rpc.stopped,
         "failures":dict(failures),"supplement_sha256":digest(args.output)},indent=2),flush=True)

if __name__=="__main__":main()
