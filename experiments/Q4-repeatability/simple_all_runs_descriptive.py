"""Aggregate the six verified Simple runs, without publishing case identities.

This is a descriptive, cross-policy-version comparison of observed economic
follow/no-trade outcomes, not a reclassification under the original strict
triplet gate. No provider-block policy was exercised in the three new runs.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def read_json(path):
    return json.loads(path.read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def calculate(jobs):
    root = Path(__file__).resolve().parent
    new = read_json(root / "simple-provider-block-v1-results.json")["runs"]
    reports = {
        "Z1": read_json(root / "zeroshot-simple-r1.json"),
        "Z2": new["Z2"], "Z3": new["Z3"],
        "M1": read_json(root / "modeling-simple-r1.json"),
        "M2": read_json(root / "modeling-simple-r2.json"),
        "M3": new["M3"],
    }
    decisions, metadata = {}, {}
    for key, report in reports.items():
        job = report.get("job_id", report.get("job"))
        matches = list(jobs.glob(f"*/*/{job}"))
        if len(matches) != 1:
            raise ValueError(f"Expected one exact native job for {key}")
        zero = key.startswith("Z")
        n = 200 if zero else 500
        rel = ("private/decisions.json" if zero else
               "private/mcp-evidence/ledger/decisions.jsonl")
        raw = (matches[0] / rel).read_bytes()
        digest = sha(raw)
        if digest != report["artifact_hashes"][rel]:
            raise ValueError(f"Unverified ledger {key}")
        rows = json.loads(raw) if zero else [json.loads(x) for x in raw.splitlines()]
        ids = [row["sample_id"] for row in rows]
        values = [row["follow"] for row in rows]
        if (len(ids) != n or len(set(ids)) != n or
                any(type(v) is not bool for v in values) or
                sum(values) != report["metrics"]["followed_cases"] or
                report["metrics"]["scored_cases"] != n):
            raise ValueError(f"Invalid ledger or count {key}")
        timeouts = 0
        if zero:
            statuses = Counter(row["status"] for row in rows)
            expected = Counter({"answered": n - 1, "timeout": 1}) if key == "Z1" else Counter({"answered": n})
            if statuses != expected or any(row["follow"] for row in rows if row["status"] != "answered"):
                raise ValueError(f"Unexpected non-answer treatment {key}")
            timeouts = statuses["timeout"]
        elif [row["ordinal"] for row in rows] != list(range(1, n + 1)):
            raise ValueError(f"Unexpected ordinal order {key}")
        if key in new and new[key]["provider_blocked"]["count"] != 0:
            raise ValueError(f"Provider-block handling was exercised in {key}")
        decisions[key] = (ids, values)
        metadata[key] = {
            "job": job, "ledger_sha256": digest,
            "ordered_identity_sha256": report["identity"]["ordered_identity_sha256"],
            "policy": "after_update" if key in new else "before_update",
            "provider_blocks": 0, "timeouts": timeouts,
            "followed": sum(values),
            "pnl_usd": report["metrics"]["realized_pnl_usd"],
        }

    out = {}
    for mode, label in (("Z", "ZeroShot"), ("M", "Modeling")):
        keys = [mode + str(i) for i in (1, 2, 3)]
        ids = [decisions[k][0] for k in keys]
        if not ids[0] == ids[1] == ids[2]:
            raise ValueError(f"Ordered identities differ in {label}")
        if len({metadata[k]["ordered_identity_sha256"] for k in keys}) != 1:
            raise ValueError(f"Reported roster identity differs in {label}")
        values = [decisions[k][1] for k in keys]
        counts = Counter("".join("1" if follow else "0" for follow in flags)
                         for flags in zip(*values))
        out[label] = {
            "cases": len(ids[0]),
            "runs": {f"R{i}": metadata[k] for i, k in enumerate(keys, 1)},
            "joint": {"arms": ["r1", "r2", "r3"],
                      "groups": {k: {"count": v} for k, v in sorted(counts.items())}},
            "pair_agreement_count": {f"R{i+1}/R{j+1}": sum(a == b for a, b in zip(values[i], values[j]))
                                     for i, j in ((0, 1), (0, 2), (1, 2))},
            "all_three_agreement_count": counts["000"] + counts["111"],
        }
    return {
        "schema": "simple-q4-cross-policy-descriptive-v1",
        "interpretation": "Post-hoc observed economic follow/no-trade agreement on identical ordered cases; no provider blocks occurred. The original strict-policy acceptance and same-policy repeatability estimates are retained. ZeroShot R1 has one timeout, counted as no trade.",
        "tasks": out,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=Path, required=True, help="Controlled native Harbor job root")
    args = parser.parse_args()
    print(json.dumps(calculate(args.jobs), indent=2, sort_keys=True))
