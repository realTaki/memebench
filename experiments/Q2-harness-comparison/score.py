"""Compare the reviewed native Harbor Luna cohort without calling a model.

Only public aggregates are emitted. Private batch/roster receipts are read locally
and matched to the published reviewed cohort's hashes; no new inference or retry.
"""
import argparse
from collections import defaultdict
import hashlib
import itertools
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE.parent / "Q1-mcp-ablation"))

import pyarrow.parquet as pq
from paired import paired_summary
from tasks.copy_trading_zeroshot.inputs import TASK_FILENAME
from tasks.copy_trading_zeroshot.release import COHORTS, dataset_identity, receipt, verify_files
from tasks.copy_trading_zeroshot.score_run import FIELDS, replay_metrics

ARMS = ("Simple", "Pi", "Codex")
HARNESSES = dict(zip(ARMS, ("simple-agent", "pi-agent-session", "codex-sdk")))
SOURCE = "benchmarks/copy_trading_zeroshot/native-local-luna-medium-seed42-200.md"
# Exact accepted artifacts from the published report, including the owner-reviewed
# Codex #108 replacement. Original failed attempts are not rewritten or counted twice.
PINS = {
    "Simple": ("03d61c08f6ef3557562249c5a07ee2359788b7825fe8cf1d44e1d7afd7da27e1",
               "1204a8d9d154a7ff782ba911ba5141690e49221d49fdee4f62b180dcad854108"),
    "Pi": ("a317c3f3e56912176d59dc0af092746ea0f17f1ae85bb586848dac4326d59ef9",
           "63a056b23da3137aa6037e406456cb758919c423dc4d4c79ae61c072f13e6a34"),
    "Codex": ("86112e09910ff32a52f412502545ab1e7f5539e1d1fc8ce6ccf1d25b19449abb",
              "cfc48ec1d10062b5837785aaf58df6e11a1e0fe58c600adca8faebc854c153b4"),
}
SCORER_SHA256 = "b0f34086f6b59ea6f08a60ea6f4d955aa13b271cbbaed7170c6f2f5ff4176abf"
QUEUE_SHA256 = COHORTS[200][1]


def require(ok, text):
    if not ok:
        raise ValueError(text)


def read(path, expected=None):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(expected is None or digest == expected, f"Reviewed artifact mismatch: {path.name}")
    return json.loads(raw), digest


def load_arm(name, job, roster_path):
    summary, batch_hash = read(job / "batch-result.json", PINS[name][0])
    ledger_path = job / "private/decisions.json"
    if not ledger_path.is_file():
        ledger_path = job / "decisions.json"  # reviewed reconciliation archive
    ledger, ledger_hash = read(ledger_path, PINS[name][1])
    require(summary["ledger_sha256"] == ledger_hash and summary["synthetic"] is False
            and summary["official_cohort"] is True and (summary["seed"],summary["size"],summary["scored_cases"]) == (42,200,200)
            and summary["evaluation_protocol"] == "local-query-artifact-native-v2"
            and summary["provider_usage"]["models"] == ["gpt-6-luna"]
            and summary["status_counts"] == {"answered":200,"timeout":0,"no_answer":0},
            f"{name}: not the complete accepted native cohort")
    agg, _ = read(job / "aggregate.json")
    require(agg["task"] == "copy_trading" and agg["dataset"] == dataset_identity()
            and agg["queue"] == {"seed":42,"count":200,"paper_only":True}
            and agg["metrics"] == summary["metrics"]
            and agg["system"]["harness"] == HARNESSES[name]
            and agg["system"]["returned_model"] == "gpt-6-luna"
            and agg["system"]["requested_model"] == "gpt-6-luna"
            and agg["system"]["reasoning_effort"] == "medium"
            and agg["system"]["auth_mode"] == "subscription_oauth"
            and agg["system"]["evaluation_protocol"] == "local-query-artifact-native-v2",
            f"{name}: aggregate incompatible with the native treatment")
    published,_ = read(ROOT / "benchmarks/copy_trading_zeroshot" /
                       (HARNESSES[name] + "+GPT-6-Luna-Medium/native-local-paper-seed42-200/results.json"))
    require(published == agg, f"{name}: aggregate differs from the reviewed published result")
    roster, roster_hash = read(roster_path)
    require(roster["schema"]=="memebench-zeroshot-roster-v1" and roster["dataset"]==dataset_identity()
            and (roster["seed"],roster["size"],roster["paper_only"])==(42,200,True)
            and roster["commit"]==summary.get("roster_commit",roster["commit"])
            and roster["release"]==receipt(roster["commit"],200)
            and roster["queue_sha256"]==QUEUE_SHA256, f"{name}: roster incompatible with native receipt")
    cases = roster["cases"]
    require(len(ledger)==len(cases)==200, f"{name}: incomplete ledger")
    ids=[case["sample_id"] for case in cases]
    require(len(set(ids))==200 and hashlib.sha256("".join(s+"\n" for s in ids).encode()).hexdigest()==QUEUE_SHA256,
            "Wrong ordered paper cohort")
    for i,(case,row) in enumerate(zip(cases,ledger,strict=True),1):
        require(case["item"]==row["item"]==i and case["sample_id"]==row["sample_id"]
                and row["release"]==roster["release"] and row["status"]=="answered"
                and type(row["follow"]) is bool and 0<=row["seconds"]<=300,
                f"{name}: unverified selected decision at ordinal {i}")
    return {"summary":summary,"aggregate":agg,"cases":cases,"votes":[row["follow"] for row in ledger],
            "batch_sha256":batch_hash,"ledger_sha256":ledger_hash,"roster_sha256":roster_hash}


def load_replay(examples,cases):
    """Bind the already verified native row coordinates to the pinned task data."""
    file=pq.ParquetFile(examples/TASK_FILENAME)
    by_group=defaultdict(list)
    for i,case in enumerate(cases):
        g,offset=case["row_group"],case["offset"]
        require(type(g) is int and 0<=g<file.num_row_groups and type(offset) is int and
                0<=offset<file.metadata.row_group(g).num_rows, "Invalid native row location")
        by_group[g].append((i,offset,case["sample_id"]))
    rows=[None]*len(cases)
    for g,group in by_group.items():
        table=file.read_row_group(g,columns=[*FIELDS,"token_address","is_paper_sample","wallet_prior_tokens"],use_threads=False)
        for (i,_,sid),row in zip(group,table.take([member[1] for member in group]).to_pylist(),strict=True):
            require(row["sample_id"].hex()==sid and row["is_paper_sample"] is True
                    and row["wallet_prior_tokens"]>=16, "Native roster row mismatch")
            rows[i]=row
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("--shared",type=Path,required=True)
    p.add_argument("--examples",type=Path,required=True)
    p.add_argument("--simple-job",type=Path,required=True,help="Reviewed Simple native job directory")
    p.add_argument("--pi-job",type=Path,required=True,help="Reviewed Pi native job directory")
    p.add_argument("--codex-job",type=Path,required=True,help="Owner-reviewed Codex reconciliation directory")
    p.add_argument("--codex-roster",type=Path,required=True,help="Original accepted native Codex private/roster.json")
    a=p.parse_args()
    require(hashlib.sha256((ROOT/"tasks/copy_trading_zeroshot/score_run.py").read_bytes()).hexdigest()==SCORER_SHA256,
            "The canonical scorer changed since the reviewed runs; review the difference before analysis")
    verify_files(a.shared,a.examples)
    jobs={"Simple":a.simple_job,"Pi":a.pi_job,"Codex":a.codex_job}
    evidence={name:load_arm(name,job,a.codex_roster if name=="Codex" else job/"private/roster.json")
              for name,job in jobs.items()}
    common=evidence["Simple"]["cases"]
    require(all(e["cases"]==common for e in evidence.values()),"Native arms do not have identical ordered sample coordinates")
    rows=load_replay(a.examples,common)
    mints=[row["token_address"] for row in rows]
    metrics={}
    for name,e in evidence.items():
        result,replay=replay_metrics([(case["sample_id"],vote,row)
              for case,vote,row in zip(common,e["votes"],rows,strict=True)])
        require(result==e["summary"]["metrics"],f"{name}: canonical replay does not match the reviewed aggregate")
        metrics[name]={**result,"follow_rate_pct":100*result["followed_cases"]/200,
                       "status_counts":e["summary"]["status_counts"],"batch_sha256":e["batch_sha256"],
                       "ledger_sha256":e["ledger_sha256"],"roster_sha256":e["roster_sha256"],
                       "source_code_commit":e["aggregate"]["code_commit"]}
    contrasts={}
    for first,second in itertools.combinations(ARMS,2):
        aa,bb=evidence[first]["votes"],evidence[second]["votes"]
        x,y=metrics[first],metrics[second]
        contrasts[f"{second} minus {first}"]={
            "delta":{k:y[k]-x[k] if x[k] is not None and y[k] is not None else None for k in
                     ("follow_rate_pct","gross_buy_usd","realized_pnl_usd","return_pct")},
            "paired_flips":{"follow_to_skip":sum(a and not b for a,b in zip(aa,bb,strict=True)),
                            "skip_to_follow":sum(not a and b for a,b in zip(aa,bb,strict=True))},
            "uncertainty":paired_summary(mints,aa,bb,replay)}
    out={"experiment":"Q2-harness-comparison","status":"verified-native-local-reviewed-600",
         "dataset":dataset_identity(),"queue":{"seed":42,"count":200,"paper_only":True,"sha256":QUEUE_SHA256},
         "model":"gpt-6-luna","reasoning_effort":"medium","case_timeout_seconds":300,
         "evaluation_protocol":"local-query-artifact-native-v2","source_report":SOURCE,
         "scorer_sha256":SCORER_SHA256,"arms":metrics,"contrasts":contrasts,
         "scope":"Local exploratory comparison of reviewed accepted native answers; no new inference. "
                 "Original faults and all-attempt usage remain in source report. Unadjusted mint-cluster "
                 "bootstrap measures case-mix uncertainty, not repeated-run uncertainty."}
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
