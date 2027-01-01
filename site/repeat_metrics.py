#!/usr/bin/env python3
"""Verify/refresh one representative per model × Harness × task.

The registered historical core and comparable completed full-evidence Q4/Q1
observations are distinct, not a new strict repeatability experiment. The
original main-board scorecards remain untouched. The fixed common-tail aggregate
receipt is derived from authorized local accepted ledgers, never raw case data.
"""
import argparse
from collections import defaultdict
import hashlib
import html
import json
import math
from pathlib import Path
import re
import statistics

from derive_repeat_receipt import registry, CORE, Q4, TRIM, TERRA_Z_ROLE, terra_z_group
from token_metrics import ARTICLE, REPORT, ATTR, token_data

RECEIPT = Path("site/repeat_observations.json")
RATES = Path("tasks/copy_trading_zeroshot/api_reference_rates.json")
BLOCK = re.compile(r'(?s)(<!-- repeat-metrics:start -->).*?(<!-- repeat-metrics:end -->)')
HARNESSES = {"simple": "Simple Agent", "pi": "Pi", "codex": "Codex"}
KEYS = ("cases", "copied", "invested", "pnl", "roi")


def read(repo,path):
    raw=(repo/path).read_bytes()
    return json.loads(raw),hashlib.sha256(raw).hexdigest()


def number(text):
    return None if text in (None,"") else float(text)


def primary_map(page):
    out={}
    for article in ARTICLE.finditer(page):
        src=REPORT.search(article.group())
        assert src
        path=src.group(1)+".json"
        assert path not in out
        out[path]=dict(ATTR.findall(article.group().split(">",1)[0]))
    assert len(out)==24
    return out


def identity_guard(repo, r, a, core):
    d=r["doc"];m=d["metrics"];group=r["group"].split("-")
    model="gpt-6-luna" if group[0]=="luna" else "gpt-6.1-terra"
    mode="ZeroShot" if group[-1]=="zero" else "Modeling"
    n=200 if mode=="ZeroShot" else 500
    assert m["scored_cases"]==n
    new_terra_zero = terra_z_group(r["group"])
    if new_terra_zero:
        full = a["full"]
        assert "trim" not in a and full["cases"] == n
        for k, v in (("copied","followed_cases"),("invested","gross_buy_usd"),("pnl","realized_pnl_usd"),("roi","return_pct")):
            assert (full[k] is None and m[v] is None or full[k] is not None and m[v] is not None
                    and math.isclose(full[k],m[v],rel_tol=1e-12,abs_tol=1e-9))
        assert a["observed_timeouts"]==d["status_counts"]["timeout"]
        assert a["observed_no_answers"]==d["status_counts"]["no_answer"]
        blocks=d.get("provider_blocked",{}).get("count",0)
        assert a["observed_provider_blocks"]==blocks<=a["observed_no_answers"]
        assert 0<=m["followed_cases"]<=d["status_counts"]["answered"]
    else:
        assert a["trim"]["cases"]== (190 if n==200 else 476)
        assert a["observed_provider_blocks"]==0  # historical 39 exact receipt
    assert a["ordered_cohort_sha256"]==core["task_rosters"][mode]["ordered_identity_sha256"]
    expect_prompt=core["task_rosters"][mode]["instruction_sha256"]
    expect_proj=("66092fee3b848af9b48dace8d5802493e4d526abf637d53e3244690f5b40e651" if n==200 else
                 "b46cc649edc8e5d21759d9ed5b026533d7d751c0a443152a16cecd1ac634d0c9")
    prov=d.get("provenance",{});identity=d.get("identity",{})
    if r["role"]=="core":
        assert prov["task_instruction_sha256"]==expect_prompt and prov["evidence_projection"]=="full" and prov["evidence_projection_sha256"]==expect_proj
    elif r["role"]==TERRA_Z_ROLE:
        assert new_terra_zero and d["status"]=="native_complete_independently_verified"
        assert prov["task_instruction_sha256"]==expect_prompt and prov["evidence_projection"]=="full" and prov["evidence_projection_sha256"]==expect_proj
        assert d["ordered_cohort_sha256"]==a["ordered_cohort_sha256"]
        assert d["provider_block_policy"]=="explicit-provider-block-v1"
    elif identity:
        assert identity["task_instruction_sha256"]==expect_prompt and identity["evidence_projection"]=="full" and identity["evidence_projection_sha256"]==expect_proj
        assert identity["ordered_identity_sha256"]==a["ordered_cohort_sha256"]
    elif r["role"]=="full-control":
        assert d["requested_model"]==model and d["projection"]=="full" and d["instruction_sha256"]==expect_prompt and d["evidence_projection_sha256"]==expect_proj and d["cohort_sha256"]==a["ordered_cohort_sha256"]
    else:
        # Published Terra solo aggregate binds the exact common V2 roster and
        # verified native complete triplet; source reports pin the full plan.
        s,_=read(repo,Path(r["report"]));assert r["role"]=="q4-solo"
        assert s["verified_completed_slots"]==s["planned_slots"]==6 and s["common_ordered_identity_sha256"]==a["ordered_cohort_sha256"]
        h=HARNESSES[group[1]]
        assert s["triplets"][h]["repeats"][r["selector"][-1]]["job"]==r["job"]
        assert d["policy"]=="explicit-provider-block-v1-stop-persistent"
    # The public original receipt hashes are exact; derived aggregate cannot
    # silently substitute a different ledger or roster.
    lp="private/decisions.json" if n==200 else "private/mcp-evidence/ledger/decisions.jsonl"
    rp="private/roster.json" if n==200 else "private/roster/roster.json"
    artifacts=d.get("artifact_hashes",{})
    lh=artifacts.get(lp) or d.get("ledger_sha256") or prov.get("ledger_sha256") or prov.get("progressive_history",{}).get("ledger_sha256")
    rh=artifacts.get(rp) or prov.get("roster_sha256") or identity.get("roster_sha256")
    assert lh==a["ledger_sha256"] and rh==a["roster_sha256"]
    return n,model,mode


def source_values(repo,r,a,primary,rates):
    d=r["doc"];n=d["metrics"]["scored_cases"];role=r["role"];z=n==200
    m=d["metrics"]
    # Core values are the unchanged accepted homepage data, not a new score.
    if role=="core":
        p=primary[r["report"]]
        assert int(p["cases"])==n and int(p["copied"])==m["followed_cases"]
        assert float(p["pnl"])==m["realized_pnl_usd"] and float(p["invested"])==m["gross_buy_usd"]
        assert p["currency"]=="USD"
        token=(int(p["token-input"]),int(p["token-output"]),int(p["token-cached"]),int(p["token-cache-metered"]),p["token-scope"])
        time=number(p["time"]);cost=100*number(p["cost"])/n
        if "trim" in a:
            assert all(number(p["trim-"+k])==a["trim"][k] or number(p["trim-"+k]) is not None and a["trim"][k] is not None and math.isclose(number(p["trim-"+k]),a["trim"][k],abs_tol=1e-9,rel_tol=1e-12) for k in KEYS)
    elif "verified_modeling" in d or "observations" in d:
        u=d["observations"]["selected_all_scored_usage"] if z else d["verified_modeling"]["provider_usage"]
        token=token_data(u)
        time=d["observations"]["selected_time_per_task_seconds"] if z else d["verified_modeling"]["time"]["live_seconds"]/n
        cost=100*d["reference_api_equivalent_cost"]["usd"]/n if "reference_api_equivalent_cost" in d else None
    elif "reference_api_equivalent_usd" in d:
        token=token_data({"meter_files_present":1,"usage":d["meter"]})
        time=a["native_phase_time"]["time_seconds_per_task"] if z else d["timing"]["live_seconds"]/n
        cost=100*d["reference_api_equivalent_usd"]/n
    elif "native_meter_receipt" in d:
        token=token_data({"meter_files_present":1,"usage":d["native_meter_receipt"]})
        time=d["time"]["live_seconds"]/n;cost=None
    else:
        u=d["native_usage"];i,o,c=(u[k] for k in ("input_tokens","output_tokens","cached_input_tokens"))
        assert u["total_tokens"]==i+o and math.isclose(d["native_input_cache_hit_rate"],c/i,rel_tol=1e-12)
        token=i,o,c,i,"sdk-turn" if "-codex-" in r["group"] else "terminal"
        time=d["live_seconds_per_task"];cost=None
    i,o,c,metered,scope=token
    new_terra_zero=terra_z_group(r["group"])
    if not new_terra_zero:
        assert all(type(v) is int for v in token[:4]) and i+o>0 and 0<=c<=metered<=i
    else:
        # token_data uses None for missing/unmetered fields. Never reject a
        # valid completed financial observation only for missing cache data;
        # never treat that missing count as zero.
        assert ((i is None and o is None) or (type(i) is int and type(o) is int and i+o>0))
        assert ((c is None and metered is None) or (i is not None and type(c) is int and type(metered) is int and 0<=c<=metered<=i))
    if cost is None and i is not None and o is not None and c is not None and metered==i:
        key="openai/gpt-6-luna" if r["group"].startswith("luna") else "openai/gpt-6.1-terra"
        rate=rates[key]["per_million"]
        cost=100*((i-c)*rate["uncached_input"]+c*rate["cached_input"]+o*rate["output"])/1e6/n
    if not new_terra_zero:
        assert math.isfinite(cost) and math.isfinite(time) and cost>=0 and time>=0
    else:
        assert (cost is None or math.isfinite(cost) and cost>=0) and (time is None or math.isfinite(time) and time>=0)
    # Only existing historical observations retain hidden trim receipts.
    out={"repeat":r["label"],"source":r["report"],"source-sha256":r["report_sha256"],
            "job":r["job"],"role":role,"cases":n,"copied":d["metrics"]["followed_cases"],
            "invested":d["metrics"]["gross_buy_usd"],"pnl":d["metrics"]["realized_pnl_usd"],"roi":d["metrics"]["return_pct"],
            "time":time,"cost":cost,"token-input":i,"token-output":o,"token-cached":c,"token-cache-metered":metered,"token-scope":scope,
            "timeouts":a["observed_timeouts"],"provider-blocks":a["observed_provider_blocks"]}
    if "trim" in a: out.update({"trim-"+k:v for k,v in a["trim"].items()})
    if new_terra_zero:
        out["no-answers"]=a["observed_no_answers"]
        if role == TERRA_Z_ROLE: out["peer-load"]=d["actual_execution_topology"]["condition"]
    return out


def load_groups(repo,page=None):
    page=page if page is not None else (repo/"site/index.html").read_text()
    primary=primary_map(page);core,_=read(repo,CORE)
    receipt,rs=read(repo,RECEIPT);trim,ts=read(repo,TRIM);rates,rate_sha=read(repo,RATES)
    assert receipt["schema"]=="memebench-leaderboard-descriptive-repeat-receipt-v2" and receipt["common_tail_receipt_sha256"]==ts
    for mode in ("ZeroShot","Modeling"):
        t=trim["task"]["copy_trading_zeroshot" if mode=="ZeroShot" else "copy_trading_modeling"]
        q=receipt["tasks"][mode]
        assert q["excluded_ordinal_set_sha256"]==t["excluded_ordinal_set_sha256"] and q["retained"]==t["retained_cases"]
    rows=registry(repo);assert len(rows)==len(receipt["runs"]) and len(rows)>=39
    groups=defaultdict(list)
    for r,a in zip(rows,receipt["runs"],strict=True):
        assert all(a[k]==v for k,v in r.items() if k!="doc")
        identity_guard(repo,r,a,core)
        groups[r["group"]].append(source_values(repo,r,a,primary,rates))
    result=[]
    for key,v in groups.items():
        model,harness,task=key.split("-")
        label="GPT-6 Luna" if model=="luna" else "GPT-6.1 Terra"
        mode="ZeroShot" if task=="zero" else "Modeling"
        assert v[0]["role"]=="core" and len({r["job"] for r in v})==len(v)
        result.append({"attrs":{"repeat-group":key,"task":mode,"harness":HARNESSES[harness],"model":label,
                                "receipt-sha256":rs,"rate-sha256":rate_sha},"runs":v})
    historical=[g for g in result if not terra_z_group(g["attrs"]["repeat-group"])]
    new=[g for g in result if terra_z_group(g["attrs"]["repeat-group"])]
    assert len(historical)==9 and sorted(len(g["runs"]) for g in historical)==[4]*7+[5,6]
    assert len(new)<=3 and all(len(g["runs"]) in (2,3) for g in new)
    return result


def attrs(values):
    return "".join(f' data-{k}="{html.escape("" if v is None else str(v),quote=True)}"' for k,v in values.items())


def markup(groups):
    out=['<!-- repeat-metrics:start -->','      <div id="repeat-runs" hidden>']
    for g in groups:
        out.append('        <div'+attrs(g["attrs"])+'>')
        for r in g["runs"]:out.append('          <span'+attrs(r)+'></span>')
        out.append('        </div>')
    out.extend(['      </div>','      <!-- repeat-metrics:end -->'])
    return "\n".join(out)


def refresh(page,repo):
    groups=load_groups(repo,page)
    result,count=BLOCK.subn(lambda _:markup(groups),page)
    assert count==1
    return result,groups


CORE_SECTION = re.compile(r'(?s)<section id="core">.*?</section>')
CORE_CELL = re.compile(r'(?s)<td data-status="complete">.*?</td>')
CORE_REPEAT = re.compile(r'(?s)<!-- core-repeat:start -->.*?<!-- core-repeat:end -->')


def cash(value):
    return ("−" if value<0 else "+" if value>0 else "") + f"${abs(value):,.2f}"


def mean_count(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


def refresh_progress(page,groups):
    """Same verified full-evidence groups as homepage. Only #core changes."""
    by_source={g["runs"][0]["source"]:g for g in groups}
    found=set()
    def section(match):
        original=CORE_REPEAT.sub("",match.group())
        def cell(m):
            text=m.group()
            src=REPORT.search(text)
            if not src:return text
            g=by_source.get(src.group(1)+".json")
            if not g:return text
            rows=g["runs"];n=len(rows);cases=rows[0]["cases"]
            assert all(r["cases"]==cases for r in rows)
            follow=statistics.mean(r["copied"] for r in rows)
            pnl=statistics.mean(r["pnl"] for r in rows)
            label=cash(pnl);count=mean_count(follow)
            data=attrs({"repeat-n":n,"mean-pnl":pnl,"mean-copied":follow,"cases":cases,
                        "mean-pnl-label":label,"mean-follows-label":count})
            roster=[]
            for r in rows:
                path="https://github.com/realTaki/memebench/blob/main/"+r["source"]
                status=""
                if terra_z_group(g["attrs"]["repeat-group"]):
                    details=[]
                    if r["role"]==TERRA_Z_ROLE:
                        details.append(r["peer-load"]+" (descriptive)")
                    if r["timeouts"]:details.append(f'{r["timeouts"]} timeout')
                    if r["provider-blocks"]:details.append(f'{r["provider-blocks"]} provider block')
                    others=r["no-answers"]-r["provider-blocks"]
                    if others:details.append(f'{others} other no answer')
                    if details:
                        fault=r["timeouts"] or r["no-answers"]
                        status=" · "+", ".join(details)+(" (faults scored as no trade)" if fault else "")
                roster.append(f'<li><a href="{html.escape(path,quote=True)}">{html.escape(r["repeat"])}</a> · {r["copied"]}/{cases} · {cash(r["pnl"])}{status}</li>')
            detail=f'<details class="core-repeat-runs"><summary>{n} observed runs</summary><ul>'+''.join(roster)+'</ul></details>'
            block=f'<!-- core-repeat:start --><div class="core-repeat-aggregate"{data}><strong>{label}</strong><small>{count}/{cases} mean · n={n}</small>{detail}</div><!-- core-repeat:end -->'
            found.add(g["attrs"]["repeat-group"])
            return text.replace('>', '>'+block, 1)
        return CORE_CELL.sub(cell,original)
    result,n=CORE_SECTION.subn(section,page)
    assert n==1 and found=={g["attrs"]["repeat-group"] for g in groups}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--repo",type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument("--html",type=Path);p.add_argument("--write",action="store_true");a=p.parse_args()
    site=a.html or a.repo/"site/index.html";old=site.read_text();expected,groups=refresh(old,a.repo)
    if a.write:site.write_text(expected)
    elif expected!=old:raise SystemExit("Representative repeat data out of sync with qualified reports")
    print(f"Verified {len(groups)} repeated groups / {sum(len(g['runs']) for g in groups)} distinct native runs; historical primary scorecards unchanged.")


if __name__=="__main__":
    main()
