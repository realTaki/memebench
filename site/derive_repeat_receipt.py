#!/usr/bin/env python3
"""Derive aggregate common-tail sensitivity and missing native phase time from retained
accepted MEMEBench evidence. Requires authorized local Harbor receipts and V1/V2
datasets; no inference, no raw-case export, no changes to scores.
"""
import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
Q4 = Path("experiments/Q4-repeatability")
Q1 = Path("experiments/Q1-mcp-ablation/luna-pi-codex-extension-results.json")
CORE = Path("experiments/Q3-model-comparison/full-core-harness-panels.json")
TRIM = Path("benchmarks/common-tail-trim-v1.json")
TERRA_Z = Q4 / "terra-zeroshot-descriptive-registry.json"
TERRA_Z_ROLE = "q4-descriptive"
TERRA_Z_SCOPE = "terra-zeroshot-full-evidence-descriptive"
TERRA_HARNESSES = {"Simple": "simple-agent", "Pi": "pi-agent-session", "Codex": "codex-sdk"}
Z_PROJECTION_SHA = "66092fee3b848af9b48dace8d5802493e4d526abf637d53e3244690f5b40e651"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(repo, p):
    raw = (repo / p).read_bytes()
    return json.loads(raw), sha(raw)

def digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def terra_z_group(group):
    return group in {f"terra-{h.lower()}-zero" for h in TERRA_HARNESSES}


def validate_terra_z_report(doc, entry, core_entry, roster, core_doc):
    """Verify a published independent terminal receipt against locked identity.

    The authoritative host also checks the actual seal and native ledger in
    accepted(). The public registry never accepts a queued or live job.
    """
    harness = TERRA_HARNESSES[entry["harness"]]
    assert doc["schema"] == "memebench-terra-zeroshot-descriptive-repeat-v1"
    assert doc["status"] == "native_complete_independently_verified"
    assert doc["job"] == entry["job"] and doc["ordinal"] == entry["ordinal"]
    assert doc["scope"] == TERRA_Z_SCOPE
    assert doc["model"] == "gpt-6.1-terra" and doc["harness"] == harness and doc["reasoning_effort"] == "medium"
    assert (doc["seed"], doc["count"], doc["projection"], doc["timeout_seconds"]) == (42, 200, "full", 300)
    assert doc["historical_core_job"] == core_entry["job"]
    assert doc["historical_core_report_sha256"] == core_entry["report_sha256"]
    assert doc["dataset"] == roster["dataset"]
    assert doc["independent_terminal_receipt_sha256"] == entry["terminal_receipt_sha256"]
    assert all(digest(doc[k]) for k in ("independent_terminal_receipt_sha256", "qualification_sha256", "actual_live_start_receipt_sha256"))
    prov = doc["provenance"]
    assert len(doc["frozen_source"]) == 40 and all(c in "0123456789abcdef" for c in doc["frozen_source"])
    assert prov["code_commit"] == doc["frozen_source"]
    prior = core_doc["provenance"]
    for key in ("configuration", "runtime_configuration", "signal_identity_policy", "signal_metadata_proof_sha256",
                "task_instruction_version", "evaluation_protocol"):
        assert prov[key] == prior[key], key
    assert prov["configuration"]["sha256"] == core_entry["configuration_sha256"]
    assert prov["harness"] == harness and prov["model"] == "gpt-6.1-terra" and prov["auth_mode"] == "subscription_oauth"
    assert prov["evidence_projection"] == "full" and prov["evidence_projection_sha256"] == Z_PROJECTION_SHA
    assert prov["task_instruction_sha256"] == roster["instruction_sha256"]
    assert doc["ordered_cohort_sha256"] == roster["ordered_identity_sha256"]
    assert doc["provider_block_policy"] == "explicit-provider-block-v1"
    assert all(digest(prov[k]) for k in ("batch_sha256", "ledger_sha256", "roster_sha256", "plan_sha256"))
    assert doc["native_terminal_status"] == "COMPLETE exit=0 END0"
    peer = doc["actual_execution_topology"]
    assert peer["own_mcp"] is True and peer["parallel_trials_per_arm"] == 1
    assert peer["scope"] == TERRA_Z_SCOPE
    condition = peer["condition"]
    peers = peer["observed_peer_jobs"]
    assert condition in ("peer-loaded", "solo") and (condition == "peer-loaded") == bool(peers)
    assert isinstance(peers,list) and len(peers)==len(set(peers)) and doc["job"] not in peers
    assert all(isinstance(j,str) and j.startswith("copy_trading_") for j in peers)
    metrics = doc["metrics"]
    assert metrics["scored_cases"] == 200 and type(metrics["followed_cases"]) is int
    status = doc["status_counts"]
    assert set(status) == {"answered", "timeout", "no_answer"}
    assert all(type(a) is int and a >= 0 for a in status.values()) and sum(status.values()) == 200
    assert 0 <= metrics["followed_cases"] <= status["answered"]
    block = doc["provider_blocked"]; ords = block["ordinals"]
    assert block["score_treatment"] == "no_answer_zero_trade"
    assert type(block["count"]) is int and block["count"] == len(ords) <= status["no_answer"]
    assert ords == sorted(set(ords)) and all(type(i) is int and 1 <= i <= 200 for i in ords)
    gross, pnl, roi = (metrics[k] for k in ("gross_buy_usd", "realized_pnl_usd", "return_pct"))
    assert math.isfinite(gross) and gross >= 0 and math.isfinite(pnl)
    assert ((gross == 0 and metrics["followed_cases"] == 0 and pnl == 0 and roi is None)
            or (gross > 0 and metrics["followed_cases"] > 0 and roi is not None
                and math.isfinite(roi) and math.isclose(roi, 100*pnl/gross, rel_tol=1e-12, abs_tol=1e-9)))
    assert isinstance(doc["observations"]["selected_all_scored_usage"], dict)


def terra_z_registry(repo, core, existing_jobs):
    """Only actual accepted reports; absent registration means no new group."""
    if not (repo / TERRA_Z).is_file():
        return []
    manifest, _ = read(repo, TERRA_Z)
    assert manifest["schema"] == "memebench-terra-zeroshot-descriptive-registry-v1"
    entries = manifest["runs"]
    assert isinstance(entries, list) and len(entries) <= 6
    result = []
    seen = set(existing_jobs)
    roster = core["task_rosters"]["ZeroShot"]
    assert roster["seed"] == 42 and roster["count"] == 200
    for h in TERRA_HARNESSES:
        subset = sorted((e for e in entries if e["harness"] == h), key=lambda e: e["ordinal"])
        if not subset:
            continue
        assert [e["ordinal"] for e in subset] in ([2], [2, 3])
        c = core["groups"][h]["ZeroShot"]["Terra"]
        cp = Path(c["report"]); core_doc, core_digest = read(repo, cp)
        assert core_digest == c["report_sha256"] and core_doc["job_id"] == c["job"]
        group = f"terra-{h.lower()}-zero"
        assert c["job"] not in seen
        seen.add(c["job"])
        result.append({"group":group, "label":"Core", "role":"core", "report":str(cp), "selector":[],
                       "report_sha256":core_digest, "job":c["job"], "doc":core_doc})
        for e in subset:
            assert e["job"] not in seen
            assert e["job"].startswith("copy_trading_zeroshot-")
            path = Q4 / f"terra-zeroshot-{h.lower()}-r{e['ordinal']}.json"
            assert e["report"] == str(path)
            d, report_sha = read(repo, path)
            assert report_sha == e["report_sha256"]
            validate_terra_z_report(d, e, c, roster, core_doc)
            seen.add(e["job"])
            result.append({"group":group, "label":f"R{e['ordinal']}", "role":TERRA_Z_ROLE,
                           "report":str(path), "selector":[], "report_sha256":report_sha, "job":e["job"], "doc":d})
    assert sum(r["role"] == TERRA_Z_ROLE for r in result) == len(entries)
    return result


def registry(repo):
    core, _ = read(repo, CORE)
    result = []
    def add(group, label, role, path, selector=(), core_job=None):
        doc, digest = read(repo, path)
        for key in selector:
            doc = doc[key]
        job = core_job or doc.get("job_id") or doc["job"]
        result.append({"group": group, "label": label, "role": role, "report": str(path),
                       "selector": list(selector), "report_sha256": digest, "job": job, "doc": doc})
    for h in ("Simple", "Pi", "Codex"):
        for mode, model in (("ZeroShot","Luna"),("Modeling","Luna"),("Modeling","Terra")):
            t = "zero" if mode=="ZeroShot" else "modeling"
            key = f"{model.lower()}-{h.lower()}-{t}"
            v = core["groups"][h][mode][model]
            add(key, "Core", "core", Path(v["report"]), core_job=v["job"])
            if model == "Luna":
                for k in (1,2,3):
                    if h == "Simple" and (mode=="ZeroShot" and k>1 or mode=="Modeling" and k==3):
                        n = ("Z" if mode=="ZeroShot" else "M")+str(k)
                        add(key,f"Q4 R{k}","q4",Q4/"simple-provider-block-v1-results.json",("runs",n))
                    else:
                        stem = ("zeroshot" if mode=="ZeroShot" else "modeling")+f"-{h.lower()}-r{k}"
                        if h=="Codex":stem+="-replacement"
                        add(key,f"Q4 R{k}","q4",Q4/(stem+".json"))
                if h=="Pi" and mode=="ZeroShot":
                    add(key,"Q1 full","full-control",Q1,("runs","pi-zeroshot-full"))
                if h=="Codex" and mode=="Modeling":
                    add(key,"Earlier M1","supplemental",Q4/"modeling-codex-r1.json")
                    add(key,"Earlier M2","supplemental",Q4/"modeling-codex-r2-unqualified.json")
            else:
                for k in (1,2,3):
                    if h=="Simple":
                        add(key,f"Q4 R{k}","q4-solo",Q4/"terra-simple-modeling-solo-results.json",("runs",f"R{k}"))
                    else:
                        add(key,f"Q4 R{k}","q4-solo",Q4/"terra-pi-codex-modeling-solo-results.json",("runs",h,f"R{k}"))
    assert len(result)==39 and len({r["job"] for r in result})==39
    result.extend(terra_z_registry(repo, core, {r["job"] for r in result}))
    assert len({r["job"] for r in result}) == len(result)
    return result


def resolve_job(repo, job):
    root = repo/"processing/harbor-jobs"
    hits = [*root.glob("*/*/"+job), *root.glob("*/"+job)]
    assert len(hits)==1 and hits[0].resolve().is_relative_to(root.resolve()), job
    return hits[0]


def accepted(repo, r):
    d = r["doc"];n=d["metrics"]["scored_cases"];z=n==200
    dir = resolve_job(repo,r["job"])
    rp = "private/roster.json" if z else "private/roster/roster.json"
    lp = "private/decisions.json" if z else "private/mcp-evidence/ledger/decisions.jsonl"
    rb,lb = (dir/rp).read_bytes(),(dir/lp).read_bytes()
    artifacts=d.get("artifact_hashes",{});p=d.get("provenance",{});i=d.get("identity",{})
    known_rh = artifacts.get(rp) or p.get("roster_sha256") or i.get("roster_sha256")
    known_lh = artifacts.get(lp) or d.get("ledger_sha256") or p.get("ledger_sha256") or p.get("progressive_history",{}).get("ledger_sha256")
    assert known_rh==sha(rb) and known_lh==sha(lb),(r["group"],r["label"],"source custody")
    if r["role"] == TERRA_Z_ROLE:
        # Native terminal evidence was independently sealed before publication.
        # Rebind actual authoritative host artefacts rather than merely trusting
        # aggregate report metadata.
        seal, seal_hash = read(dir.parent.parent, Path("independent-terminal-receipt.json"))
        assert seal_hash == d["independent_terminal_receipt_sha256"]
        assert seal["job"] == r["job"] and seal["status"] == d["status"]
        assert seal["metrics"] == d["metrics"] and seal["status_counts"] == d["status_counts"]
        assert seal["provider_blocked"] == d["provider_blocked"]
        assert seal["qualification_sha256"] == d["qualification_sha256"]
        assert seal["actual_live_start_receipt_sha256"] == d["actual_live_start_receipt_sha256"]
        for field, path in (("batch_sha256","batch-result.json"), ("plan_sha256","batch-plan.json"),
                            ("roster_sha256",rp), ("ledger_sha256",lp)):
            assert sha((dir/path).read_bytes()) == p[field] == seal["artifact_hashes"][path]
    roster=json.loads(rb)
    ledger=json.loads(lb) if z else [json.loads(line) for line in lb.splitlines()]
    assert len(roster["cases"])==len(ledger)==n and roster["seed"]==42
    assert roster["dataset"]["task"]["version"]==(1 if z else 2)
    ids=[];coords=[];votes=[];timeouts=blocks=0
    for k,(c,l) in enumerate(zip(roster["cases"],ledger,strict=True),1):
        sid=bytes.fromhex(l["sample_id"])
        assert type(l["follow"]) is bool and (c["item"]==l["item"]==k and c["sample_id"]==l["sample_id"] if z else c["ordinal"]==l["ordinal"]==k and sha(sid)==c["opaque_id_sha256"])
        if z:
            assert l["status"] in ("answered","timeout","no_answer") and (l["status"]=="answered" or not l["follow"])
            timeouts+=l["status"]=="timeout"
            blocks+=l.get("no_answer_reason")=="provider_blocked"
        ids.append(sid);coords.append((c["row_group"],c["offset"]));votes.append(l["follow"])
    assert sum(votes)==d["metrics"]["followed_cases"] and len(set(ids))==n
    if r["role"] == TERRA_Z_ROLE:
        assert timeouts == d["status_counts"]["timeout"] and blocks == d["provider_blocked"]["count"]
        assert [k for k,l in enumerate(ledger,1) if l.get("no_answer_reason")=="provider_blocked"] == d["provider_blocked"]["ordinals"]
        assert sum(l["status"]=="answered" for l in ledger) == d["status_counts"]["answered"]
        assert sum(l["status"]=="no_answer" for l in ledger) == d["status_counts"]["no_answer"]
    ordered=sha("".join(v.hex()+"\n" for v in ids).encode()) if z else sha(b"".join(ids))
    assert ordered==roster["queue_sha256" if z else "ordered_identity_sha256"]
    if not z:
        # Accepted persistent completion contains all N actual Boolean decisions;
        # a provider STOP fault could not be treated as a fabricated decision.
        assert len(ledger)==500
    return dir,ids,coords,votes,ordered,known_rh,known_lh,timeouts,blocks


def source_rows(repo, mode, ids, coords):
    import pyarrow.parquet as pq
    p=repo/"datasets/tasks"/("copy_trading" if mode=="ZeroShot" else "copy_trading_v2")/"examples.parquet"
    before=p.stat();pf=pq.ParquetFile(p)
    groups=defaultdict(list)
    for k,(g,o) in enumerate(coords):groups[g].append((k,o))
    rows=[None]*len(ids)
    columns=["sample_id","gross_buy_cost_usd","net_swap_cashflow_usd","first_trade.amount_usd","replay_status","is_paper_sample"]
    for g,entries in groups.items():
        tab=pf.read_row_group(g,columns=columns,use_threads=False)
        for (k,_),r in zip(entries,tab.take([o for _,o in entries]).to_pylist(),strict=True):
            assert r["sample_id"]==ids[k] and r["replay_status"]=="reconciled" and r["is_paper_sample"]
            a=r["first_trade"]["amount_usd"]
            assert math.isfinite(a) and a>0
            rows[k]=(r["gross_buy_cost_usd"]/a,r["net_swap_cashflow_usd"]/a)
    after=p.stat();assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
    return rows,len(groups)


def exclusion_hash(indices, expected):
    # Original receipt's exact canonical JSON/line serialization, with ordinal
    # base checked against the registered hash rather than selecting by score.
    for vals in (sorted(i+1 for i in indices),sorted(indices)):
        forms=(json.dumps(vals).encode(),json.dumps(vals,separators=(",",":")).encode(),
               (json.dumps(vals,indent=2)+"\n").encode(),
               ("".join(f"{i}\n" for i in vals)).encode(),
               (",".join(map(str,vals))).encode(),
               b"".join(struct.pack("<I",i) for i in vals),
               b"".join(struct.pack(">I",i) for i in vals))
        if expected in {sha(b) for b in forms}:return expected
    raise ValueError("Exact registered ordinal-set hash serialization not matched")


def aggregate(rows,votes,keep):
    vals=[rows[i] for i in keep if votes[i]]
    buy=math.fsum(r[0] for r in vals);pnl=math.fsum(r[1] for r in vals)
    return {"cases":len(keep),"copied":len(vals),"invested":buy,"pnl":pnl,"roi":100*pnl/buy if buy else None}


def check(actual,metrics):
    for k,s in (("cases","scored_cases"),("copied","followed_cases"),("invested","gross_buy_usd"),("pnl","realized_pnl_usd"),("roi","return_pct")):
        a,b=actual[k],metrics[s]
        assert (a is None and b is None) or (a is not None and b is not None and math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-9)),(k,a,b)


def selected_time(dir,d):
    # New Simple Z2/Z3 report only gives wall clock; recover the existing
    # precisely selected native Agent-phase times by accepted trial ID.
    b=(dir/"batch-result.json").read_bytes()
    assert sha(b)==d["artifact_hashes"]["batch-result.json"]
    cases=json.loads(b)["cases"];durations=[];digests=[]
    assert len(cases)==200
    for c in cases:
        assert c["job"]==dir.name
        candidates=list(dir.glob(f'case-{c["item"]:03d}__*/result.json'))
        matched=[]
        for p in candidates:
            raw=p.read_bytes();q=json.loads(raw)
            if q["id"]==c["trial_id"]:matched.append((q,sha(raw)))
        assert len(matched)==1
        q,h=matched[0];a,b=(datetime.fromisoformat(q["agent_execution"][k].replace("Z","+00:00")) for k in ("started_at","finished_at"))
        s=(b-a).total_seconds();assert 0<=s<=310
        durations.append(s);digests.append(h)
    return {"time_seconds_per_task":math.fsum(durations)/200,"selected_trial_count":200,
            "selected_result_hashes_sha256":sha("".join(digests).encode()),
            "scope":"Existing selected native Agent execution phase; excludes setup/verifier"}


def derive(repo):
    reg=registry(repo);trim,trim_sha=read(repo,TRIM)
    modes={};out=[]
    for r in reg:
        dir,ids,coords,votes,order,rh,lh,timeouts,blocks=accepted(repo,r)
        d=r["doc"];n=len(ids);mode="ZeroShot" if n==200 else "Modeling"
        t=trim["task"]["copy_trading_zeroshot" if n==200 else "copy_trading_modeling"]
        assert order==t["cohort_sha256"] and n==t["original_cases"]
        if mode not in modes:
            rows,ng=source_rows(repo,mode,ids,coords)
            order_by_pnl=sorted(range(n),key=lambda i:(rows[i][1],i));cut=int(n*.025)
            omit=set(order_by_pnl[:cut]+order_by_pnl[-cut:])
            h=exclusion_hash(omit,t["excluded_ordinal_set_sha256"])
            keep=[i for i in range(n) if i not in omit]
            assert len(keep)==t["retained_cases"]
            base=aggregate(rows,[True]*n,keep)
            for k in base:
                assert math.isclose(base[k],t["baseline"][k],rel_tol=1e-12,abs_tol=1e-9)
            modes[mode]={"ids":ids,"coords":coords,"rows":rows,"keep":keep,"exclusion_hash":h,"groups":ng}
        m=modes[mode]
        assert ids==m["ids"] and coords==m["coords"]
        full=aggregate(m["rows"],votes,list(range(n)));check(full,d["metrics"])
        record={k:v for k,v in r.items() if k!="doc"}
        record.update({"ledger_sha256":lh,"roster_sha256":rh,"ordered_cohort_sha256":order,
                       "observed_timeouts":timeouts,"observed_provider_blocks":blocks})
        if terra_z_group(r["group"]):
            # The owner's new repeats use full cases. Retain existing historic
            # trim receipts byte-equivalent, never derive or rank a new trim.
            record["full"] = full
            record["observed_no_answers"] = d["status_counts"]["no_answer"]
            out.append(record)
            continue
        reduced=aggregate(m["rows"],votes,m["keep"])
        if r["role"]=="core":
            h=r["group"].split("-")[1]
            harness={"simple":"simple-agent","pi":"pi-agent-session","codex":"codex-sdk"}[h]
            model="gpt-6-luna" if r["group"].startswith("luna") else "gpt-6.1-terra"
            previous=t["arms"][harness+"+"+model]
            for k in reduced:
                a,b=reduced[k],previous[k]
                assert a==b or a is not None and b is not None and math.isclose(a,b,abs_tol=1e-9,rel_tol=1e-12)
        record["trim"] = reduced
        if r["report"].endswith("simple-provider-block-v1-results.json") and n==200:
            record["native_phase_time"]=selected_time(dir,d)
            q4,_=read(repo,Q4/"simple-provider-block-v1-results.json")
            prior=q4["posthoc_pnl_attribution"]["common_tail_trim_190"][r["label"][-2:].lower()]
            check(reduced,prior)
        out.append(record)
    scope="39 distinct completed full-evidence core/Q4/Q1-control runs in nine repeated groups. Exact roster and accepted ledgers verified; no raw per-case data. Trim uses identical prior common-tail exclusions; time only when missing in public aggregate. Not a strictly controlled repeated-run estimate."
    if len(out)>39:
        scope=f"{len(out)} distinct complete full-evidence observations in {len({r['group'] for r in out})} repeated groups. New Terra ZeroShot repeats count the verified original Core once, use the full scored roster only, and disclose actual peer load; historic 39 trim receipts retained solely for reproducibility. No raw case data or controlled variance claim."
    return {"schema":"memebench-leaderboard-descriptive-repeat-receipt-v2",
            "scope":scope,
            "common_tail_receipt_sha256":trim_sha,"tasks":{k:{"cases":len(v["ids"]),"retained":len(v["keep"]),"excluded_ordinal_set_sha256":v["exclusion_hash"],"selected_source_row_groups":v["groups"]} for k,v in modes.items()},"runs":out}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--repo",type=Path,default=ROOT);p.add_argument("--output",type=Path)
    a=p.parse_args();result=derive(a.repo);text=json.dumps(result,indent=2,sort_keys=True)+"\n"
    if a.output:
        with a.output.open("x") as f:f.write(text)
    else:print(text,end="")


if __name__=="__main__":main()
