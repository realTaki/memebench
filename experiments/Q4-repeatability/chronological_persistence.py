"""Descriptive chronological disagreement audit of sealed Q4 triplets.

No inference, raw case IDs, individual answers, or timestamps are exported.
Run on the authorized private native job custody; use the published hashes to
bind each exact original ledger. For ZeroShot sort actual case source times,
not the randomized issue order. Permutations preserve the disagreement count.
"""
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import argparse
import json
import math
import os
import random
import statistics

HERE = Path(__file__).resolve().parent
N_PERMUTATIONS = 1000
SEED = 42


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def registry():
    groups = []
    for harness, files in (
        ("Codex", ("codex-modeling-strict-triplet.json", "codex-zero-strict-triplet.json")),
        ("Pi", ("pi-modeling-triplet.json", "pi-zero-triplet.json")),
    ):
        for mode, file in zip(("Modeling", "ZeroShot"), files, strict=True):
            doc = read(HERE / file)
            rows = [(x["job"], x["ledger_sha256"]) for x in doc["receipt_hashes"]]
            groups.append((f"Luna {harness} {mode}", mode, "strict original peer-load Q4", file, rows))
    file = "simple-all-runs-descriptive.json"
    doc = read(HERE / file)
    for mode in ("Modeling", "ZeroShot"):
        rows = [(x["job"], x["ledger_sha256"]) for x in doc["tasks"][mode]["runs"].values()]
        groups.append((f"Luna Simple {mode}", mode, "descriptive mixed old/new policy; not a strict triplet", file, rows))
    file = "terra-simple-modeling-solo-results.json"
    doc = read(HERE / file)
    rows = [(x["job"], x["artifact_hashes"]["private/mcp-evidence/ledger/decisions.jsonl"]) for x in doc["runs"].values()]
    groups.append(("Terra Simple Modeling", "Modeling", "prospective stop-persistent solo triplet", file, rows))
    return groups


def job_index(root, targets):
    found = defaultdict(list)
    for base, dirs, _ in os.walk(root):
        p = Path(base)
        depth = len(p.relative_to(root).parts)
        for d in dirs[:]:
            if d in targets:
                found[d].append(p / d)
                dirs.remove(d)
            elif d.startswith(("copy_trading_modeling-", "copy_trading_zeroshot-")) or depth >= 4:
                dirs.remove(d)
    for name in targets:
        assert len(found[name]) == 1, (name, len(found[name]))
    return {name: paths[0] for name, paths in found.items()}


def parse_iso(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def source_times(examples, cases):
    # Only actual source identity and timing columns; never query trading outcomes.
    import pyarrow.parquet as pq
    file = pq.ParquetFile(examples)
    groups = defaultdict(list)
    for i, case in enumerate(cases):
        groups[case["row_group"]].append((i, case["offset"], case["sample_id"]))
    times = [None] * len(cases)
    for g, group in groups.items():
        table = file.read_row_group(g, columns=["sample_id", "first_buy_timestamp", "first_buy_block_id"], use_threads=False)
        for (i, _, sid), row in zip(group, table.take([x[1] for x in group]).to_pylist(), strict=True):
            assert row["sample_id"].hex() == sid, "Exact ZeroShot source coordinate does not match roster"
            times[i] = (row["first_buy_timestamp"], row["first_buy_block_id"])
    assert all(x is not None and x[0] is not None and x[1] is not None for x in times)
    return times


def run_input(path, mode, ledger_hash):
    if mode == "Modeling":
        r = path / "private/roster/roster.json"
        l = path / "private/mcp-evidence/ledger/decisions.jsonl"
        raw = l.read_bytes()
        assert sha256(raw).hexdigest() == ledger_hash
        ledger = [json.loads(x) for x in raw.splitlines()]
        roster = read(r)
        cases = roster["cases"]
        assert len(cases) == len(ledger) == 500
        identity = []
        times = []
        for n, (c, v) in enumerate(zip(cases, ledger, strict=True), 1):
            assert c["ordinal"] == v["ordinal"] == n
            assert sha256(bytes.fromhex(v["sample_id"])).hexdigest() == c["opaque_id_sha256"]
            assert type(v["follow"]) is bool
            identity.append((c["opaque_id_sha256"], c["row_group"], c["offset"]))
            times.append((parse_iso(c["signal_time"]), c["signal_block"]))
        assert times == sorted(times), "Native Modeling sequence is not chronological"
        return identity, times, [v["follow"] for v in ledger], {"answered": len(ledger)}, roster["ordered_identity_sha256"], digest(r), cases
    r = path / "private/roster.json"
    l = path / "private/decisions.json"
    assert digest(l) == ledger_hash
    roster, ledger = read(r), read(l)
    cases = roster["cases"]
    assert len(cases) == len(ledger) == 200
    for n, (c, v) in enumerate(zip(cases, ledger, strict=True), 1):
        assert c["item"] == v["item"] == n and c["sample_id"] == v["sample_id"]
        assert type(v["follow"]) is bool and (v["status"] == "answered" or not v["follow"])
    identity = [(c["sample_id"], c["row_group"], c["offset"]) for c in cases]
    return identity, None, [v["follow"] for v in ledger], dict(Counter(v["status"] for v in ledger)), roster["queue_sha256"], digest(r), cases


def runs(seq, target):
    lengths = []
    n = 0
    for v in seq + [not target]:
        if v == target:
            n += 1
        elif n:
            lengths.append(n)
            n = 0
    return lengths


def measures(seq):
    bad = runs(seq, True)
    good = runs(seq, False)
    trans = sum(a != b for a, b in zip(seq[:-1], seq[1:], strict=True))
    prev, nxt = seq[:-1], seq[1:]
    denom = sum(prev)
    persist = sum(a and b for a, b in zip(prev, nxt, strict=True)) / denom if denom else None
    pa, pb = statistics.mean(prev), statistics.mean(nxt)
    variance = pa * (1-pa) * pb * (1-pb)
    lag = (statistics.mean(a and b for a,b in zip(prev,nxt,strict=True))-pa*pb)/math.sqrt(variance) if variance else None
    return {"longest_disagreement": max(bad, default=0), "longest_agreement": max(good, default=0),
            "disagreement_run_count":len(bad),"transitions":trans,"p_disagree_next_given_disagree":persist,
            "lag1_pearson":lag,"disagreement_run_length_histogram":dict(sorted(Counter(bad).items()))}


def permutation_summary(seq):
    obs = measures(seq)
    rng = random.Random(SEED)
    storage = defaultdict(list)
    wanted = ["longest_disagreement","transitions","lag1_pearson"]
    for _ in range(N_PERMUTATIONS):
        trial = seq[:]
        rng.shuffle(trial)
        m = measures(trial)
        for name in wanted:
            if m[name] is not None:
                storage[name].append(m[name])
    result = {}
    for name in wanted:
        values = sorted(storage[name])
        if not values or obs[name] is None:
            result[name] = None
            continue
        # Nearest rank descriptive quantiles; +1 Monte Carlo p-value.
        q = lambda p: values[max(0, math.ceil(p*len(values))-1)]
        tail = sum(v <= obs[name] for v in values) if name=="transitions" else sum(v>=obs[name] for v in values)
        result[name]={"mean":statistics.mean(values),"p05":q(.05),"p50":q(.5),"p95":q(.95),
                      "one_sided_monte_carlo_p":(tail+1)/(len(values)+1),"permutations":len(values)}
    return obs,result


def render_svg(summary, output):
    """Aggregate chart only: no private timeline or per-case actions."""
    from html import escape
    colors={"Modeling":"#137C8B","ZeroShot":"#7B66A5"}
    rows=summary["cohorts"]
    width,height=1110,548
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
         '<rect width="100%" height="100%" rx="14" fill="#f8fafc"/>',
         '<g font-family="Arial, sans-serif" fill="#223448">',
         '<text x="32" y="38" font-size="23" font-weight="bold">Do disagreements persist along source chronology?</text>',
         '<text x="32" y="62" font-size="14" fill="#536675">Seven sealed Q4 cohorts · 1,000 count-preserving permutations each · descriptive, different conditions</text>',
         '<text x="32" y="103" font-size="14" font-weight="bold">Cohort / disagreements</text>',
         '<text x="342" y="103" font-size="14" font-weight="bold">Longest consecutive disagreement</text>',
         '<text x="785" y="103" font-size="14" font-weight="bold">Lag-one correlation</text>']
    # Left scale 0–14; right -0.10–0.30.
    bx=344; scale=22.0
    rx=790; rw=262; low=-.1; high=.3
    xf=lambda v:rx+(v-low)*rw/(high-low)
    for n in (0,4,8,12):
        x=bx+n*scale
        svg.append(f'<line x1="{x}" y1="115" x2="{x}" y2="448" stroke="#dce4ea"/>')
        svg.append(f'<text x="{x}" y="468" text-anchor="middle" font-size="12" fill="#536675">{n}</text>')
    for n in (-.1,0,.1,.2,.3):
        x=xf(n)
        svg.append(f'<line x1="{x}" y1="115" x2="{x}" y2="448" stroke="{ "#9cabb7" if n==0 else "#dce4ea"}"/>')
        svg.append(f'<text x="{x}" y="468" text-anchor="middle" font-size="12" fill="#536675">{n:+.1f}</text>')
    for i,row in enumerate(rows):
        y=140+i*46
        obs=row["observed"]; null=row["permutation_null"]; c=colors[row["task"]]
        label=row["cohort"]+(" *" if "mixed" in row["condition"] else "")
        svg.append(f'<text x="32" y="{y-2}" font-size="15" font-weight="bold">{escape(label)}</text>')
        svg.append(f'<text x="32" y="{y+15}" font-size="12" fill="#536675">{row["disagreement"]}/{row["cases"]} disagree ({100*row["disagreement"]/row["cases"]:.1f}%)</text>')
        longest=obs["longest_disagreement"]; limit=null["longest_disagreement"]["p95"]
        svg.append(f'<rect x="{bx}" y="{y-12}" width="{longest*scale}" height="16" rx="3" fill="{c}"/>')
        svg.append(f'<line x1="{bx+limit*scale}" y1="{y-16}" x2="{bx+limit*scale}" y2="{y+9}" stroke="#344556" stroke-width="2" stroke-dasharray="4 2"/>')
        svg.append(f'<text x="{bx+longest*scale+7}" y="{y+1}" font-size="12">{longest}</text>')
        lag=obs["lag1_pearson"];q=null["lag1_pearson"]["p95"]
        svg.append(f'<line x1="{xf(q)}" y1="{y-13}" x2="{xf(q)}" y2="{y+9}" stroke="#344556" stroke-width="2" stroke-dasharray="4 2"/>')
        svg.append(f'<circle cx="{xf(lag)}" cy="{y-2}" r="5.6" fill="{c}"/>')
        svg.append(f'<text x="{xf(lag)}" y="{y+15}" font-size="12" text-anchor="middle">{lag:+.3f}</text>')
    svg.extend(['<rect x="32" y="497" width="18" height="10" rx="3" fill="#137C8B"/><text x="55" y="507" font-size="12">Modeling</text>',
                '<rect x="145" y="497" width="18" height="10" rx="3" fill="#7B66A5"/><text x="168" y="507" font-size="12">ZeroShot</text>',
                '<line x1="268" y1="492" x2="268" y2="512" stroke="#344556" stroke-width="2" stroke-dasharray="4 2"/><text x="279" y="507" font-size="12">Permutation 95th percentile</text>',
                '<text x="32" y="531" font-size="12" fill="#536675">* Luna Simple mixes old/new policy and is descriptive only. Source-order grouping is not causal evidence of persistent state or market regime.</text>',
                '</g></svg>'])
    output.write_text("\n".join(svg)+"\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs", type=Path, required=True)
    p.add_argument("--zero-examples", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--chart", type=Path)
    a = p.parse_args()
    groups = registry()
    paths = job_index(a.jobs, {job for _,_,_,_,rows in groups for job,_ in rows})
    summary = []
    common = {}
    zero_times = None
    zero_identity = None
    for name,mode,condition,report,rows in groups:
        data = [run_input(paths[job],mode,h) for job,h in rows]
        ids,timing,_,_,order,_,cases = data[0]
        assert all(x[0]==ids and x[4]==order for x in data), "Triplet roster mismatch"
        if mode in common:
            assert common[mode]==ids, "Different input cohort across same-mode published groups"
        common[mode]=ids
        if mode == "Modeling":
            assert all(x[1]==timing for x in data)
            indices=list(range(len(ids)))  # exact original participant chronological order
            chronology="exact original native chronological issue order"
        else:
            if zero_times is None:
                zero_identity=ids
                zero_times=source_times(a.zero_examples,cases)
            assert ids==zero_identity
            timing=zero_times
            # Actual first-buy timestamp and block; deterministic physical row tie-break.
            indices=sorted(range(len(ids)),key=lambda i:(timing[i],ids[i][1],ids[i][2]))
            chronology="actual source first-buy timestamp/block, source row coordinate tie-break; not participant randomized order"
        seq = [len({x[2][i] for x in data})>1 for i in indices]
        obs,null=permutation_summary(seq)
        summary.append({"cohort":name,"task":mode,"condition":condition,"source_report":report,
                        "source_report_sha256":digest(HERE/report),"jobs":[j for j,_ in rows],
                        "receipt_ledger_sha256":[h for _,h in rows],"receipt_roster_sha256":[x[5] for x in data],
                        "ordered_identity_sha256":order,"cases":len(seq),"agreement":len(seq)-sum(seq),
                        "disagreement":sum(seq),"statuses":[x[3] for x in data],"chronological_order":chronology,
                        "duplicate_timestamp_block_ties":len(timing)-len(set(timing)),
                        "observed":obs,"permutation_null":null})
    out={"schema":"memebench-q4-chronological-disagreement-descriptive-v1","permutations":N_PERMUTATIONS,"random_seed":SEED,
         "comparison_scope":"All-seven existing exact-ledger cohorts; same verified source roster within each mode. Modeling and ZeroShot differ in mode, size, and sampling/time range. Luna strict peer-load, Luna Simple mixed policy descriptive, and Terra solo are distinct. Null preserves each cohort's disagreement count but not case covariates or market regimes. No causal state-memory or universal model stability claim.",
         "cohorts":summary}
    a.output.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
    if a.chart is not None:
        render_svg(out,a.chart)
    for x in summary:
        z=x["observed"]; p=x["permutation_null"]
        print(x["cohort"],"D",x["disagreement"],"/",x["cases"],"longest",z["longest_disagreement"],"lag1",round(z["lag1_pearson"],4) if z["lag1_pearson"] is not None else None,"longestNull95",p["longest_disagreement"]["p95"],"longestP",p["longest_disagreement"]["one_sided_monte_carlo_p"],"lagP",p["lag1_pearson"]["one_sided_monte_carlo_p"] if p["lag1_pearson"] else None)


if __name__=="__main__":
    main()
