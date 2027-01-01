"""Reproduce the aggregate-only Terra ZeroShot descriptive repeatability panel.

Run on the authoritative retained native checkout with the benchmark Python
environment. This is a read-only audit; no provider requests or data writes.
The historical Core is included once, and registry-listed repeats must be
independently sealed. No individual sample IDs, decisions, or raw logs are
emitted. The default rejects incomplete panels.
"""
import argparse
from collections import Counter
import itertools
import json
from pathlib import Path
import statistics
import sys

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "site"))
from derive_repeat_receipt import (
    CORE, TERRA_Z, TERRA_HARNESSES, read, sha, resolve_job,
    source_rows, aggregate, check, validate_terra_z_report,
)
from experiments.native_score import load_arm


def compare(u, v):
    assert len(u) == len(v) == 200
    bf = sum(a and b for a, b in zip(u, v, strict=True))
    bs = sum(not a and not b for a, b in zip(u, v, strict=True))
    down = sum(a and not b for a, b in zip(u, v, strict=True))
    up = sum(not a and b for a, b in zip(u, v, strict=True))
    assert bf + bs + down + up == 200
    return dict(both_follow=bf, both_skip=bs, follow_to_skip=down,
                skip_to_follow=up, changed_decisions=down + up,
                agreement_pct=100 * (bf + bs) / 200)


def build(allow_partial=False):
    reg, registry_sha = read(ROOT, TERRA_Z)
    core, core_sha = read(ROOT, CORE)
    all_jobs = set()
    fixed_cases = None
    cohort_sha = None
    results = {}
    for h, harness in TERRA_HARNESSES.items():
        c = core["groups"][h]["ZeroShot"]["Terra"]
        old, _ = read(ROOT, Path(c["report"]))
        more = sorted((r for r in reg["runs"] if r["harness"] == h),
                      key=lambda r: r["ordinal"])
        assert [r["ordinal"] for r in more] == list(range(2, 2 + len(more)))
        assert len(more) == 2 or (allow_partial and len(more) <= 2)
        selections = [(c["job"], c["report"], None)]
        selections += [(r["job"], r["report"], r) for r in more]
        actual, votes = [], []
        for name, path, entry in selections:
            assert name not in all_jobs, name
            all_jobs.add(name)
            job = resolve_job(ROOT, name)
            plan, plan_sha = read(job, Path("batch-plan.json"))
            doc, report_sha = read(ROOT, Path(path))
            arm = load_arm(harness + "+gpt-6.1-terra", job)
            assert plan["seed"] == 42 and plan["size"] == 200
            assert plan["paper_sample"] and plan["evidence_projection"] == "full"
            assert plan["requested_model"] == "gpt-6.1-terra"
            assert plan["harness"] == harness and plan["reasoning_effort"] == "medium"
            assert plan["parallel_trials"] == 1 and all(t["timeout_sec"] == 300 for t in plan["cases"])
            assert arm["metrics"] == doc["metrics"]
            assert arm["status_counts"] == doc["status_counts"]
            assert len(arm["cases"]) == len(arm["ledger"]) == arm["metrics"]["scored_cases"] == 200
            assert not arm["provenance"]["infrastructure_attempt_count"]
            assert arm["provenance"]["ledger_sha256"] == doc["provenance"]["ledger_sha256"]
            assert sha((job / "private/decisions.json").read_bytes()) == arm["provenance"]["ledger_sha256"]
            assert plan_sha == arm["provenance"]["plan_sha256"]
            if fixed_cases is None:
                fixed_cases = arm["cases"]
                cohort_sha = plan["queue_sha256"]
            assert arm["cases"] == fixed_cases and plan["queue_sha256"] == cohort_sha
            if entry is not None:
                validate_terra_z_report(doc, entry, c, core["task_rosters"]["ZeroShot"], old)
                assert entry["report_sha256"] == report_sha
                assert entry["terminal_receipt_sha256"] == sha((job.parent.parent / "independent-terminal-receipt.json").read_bytes())
                block = doc["provider_blocked"]["count"]
                topology = doc["actual_execution_topology"]
                qualification = doc["qualification_sha256"]
                receipt = entry["terminal_receipt_sha256"]
            else:
                # Legacy Core lacks the newer distinct provider-block counter.
                # All 200 were answered, so an observed blocked nonanswer is
                # absent; do not invent retrospective policy/admission metadata.
                assert arm["status_counts"] == {"answered":200,"timeout":0,"no_answer":0}
                block = 0
                topology = {
                    "recorded_native_topology": plan["execution_topology"],
                    "observed_overlap": None,
                    "interpretation": "Legacy Core shared MCP; no matched per-run peer-overlap receipt is available; not claimed equivalent to independent-MCP timing.",
                }
                qualification = receipt = None
            rows, _ = source_rows(ROOT, "ZeroShot", [bytes.fromhex(r["sample_id"]) for r in fixed_cases],
                                  [(r["row_group"], r["offset"]) for r in fixed_cases])
            v = [r["follow"] for r in arm["ledger"]]
            assert all(isinstance(x, bool) for x in v)
            votes.append(v)
            check(aggregate(rows, v, list(range(200))), arm["metrics"])
            m = arm["metrics"]
            actual.append({
                "ordinal": entry["ordinal"] if entry else 1,
                "role": "new-repeat" if entry else "historical-core",
                "job": name, "source_report": path, "report_sha256": report_sha,
                "native_ledger_sha256": arm["provenance"]["ledger_sha256"],
                "native_plan_sha256": plan_sha,
                "terminal_receipt_sha256": receipt,
                "qualification_sha256": qualification,
                "scored_cases": 200, "followed_cases": m["followed_cases"],
                "gross_buy_usd": m["gross_buy_usd"],
                "realized_pnl_usd": m["realized_pnl_usd"], "return_pct": m["return_pct"],
                "status_counts": arm["status_counts"], "observed_provider_blocked_nonanswers": block,
                "provider_block_policy": plan.get("provider_block_policy"),
                "native_mcp_source_commit": plan.get("mcp_source_commit"),
                "topology": topology,
            })
        n = len(actual)
        pairs = [{"ordinals": [i+1, j+1], "jobs": [actual[i]["job"], actual[j]["job"]],
                  **compare(votes[i], votes[j])}
                 for i,j in itertools.combinations(range(n),2)]
        bins = Counter(sum(row) for row in zip(*votes, strict=True))
        bins = {str(k): bins[k] for k in range(n+1)}
        assert sum(bins.values()) == 200
        assert sum(k * bins[str(k)] for k in range(n+1)) == sum(r["followed_cases"] for r in actual)
        roi = [r["return_pct"] for r in actual if r["return_pct"] is not None]
        result = {
            "n":n, "runs":actual,
            "equal_run_mean": {k:statistics.mean(r[k] for r in actual)
                               for k in ("followed_cases", "gross_buy_usd", "realized_pnl_usd")},
            "pairwise":pairs, "n_follow_bins":bins,
            "pnl_min_usd":min(r["realized_pnl_usd"] for r in actual),
            "pnl_max_usd":max(r["realized_pnl_usd"] for r in actual),
            "unanimous_pct":100*(bins["0"] + bins[str(n)])/200 if n>1 else None,
        }
        result["equal_run_mean"]["return_pct"] = statistics.mean(roi) if roi else None
        result["equal_run_mean"]["return_pct_defined_run_count"] = len(roi)
        results[h] = result
    if not allow_partial:
        assert len(reg["runs"]) == 6 and len(all_jobs) == 9
    return {
        "schema": "memebench-terra-zeroshot-descriptive-stability-v1",
        "status": "complete" if len(all_jobs)==9 else "partial-check-only",
        "registry_sha256": registry_sha, "historical_core_manifest_sha256": core_sha,
        "task": "ZeroShot", "seed": 42, "case_count": 200, "evidence_projection": "full",
        "ordered_cohort_sha256": cohort_sha, "dataset":core["task_rosters"]["ZeroShot"]["dataset"],
        "unique_native_runs":len(all_jobs), "new_repeat_count": len(reg["runs"]),
        "scope": "Same fixed ordered V1 sample and full evidence; historical Core counted once, six new model/Harness-specific runs, all scored cases with no trimming. Equal-run means of the full native scores. Pairwise/bins describe observed decisions, not controlled timing or generalization to a new cohort; new independent MCPs can have measured peer overlap and historical shared MCP differs. This is separate from the formal Terra Modeling500 solo study.",
        "results":results,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--partial-check", action="store_true", help="Only validate currently accepted ledgers without requiring all three triplets")
    a = p.parse_args()
    print(json.dumps(build(a.partial_check), indent=2, sort_keys=True))
