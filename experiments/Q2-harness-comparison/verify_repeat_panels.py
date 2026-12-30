"""Read existing verified Q4 Luna repetitions for a descriptive Q2 view.

No inference or raw decisions, source positions, or timestamps are exported.
The earlier Q2 full-core comparison is a different cohort of executions and
cannot be substituted as repetition 1. The exact ordered cases are checked
against native ledgers, but the source revisions, peer timing and policy
versions are not assumed identical across harnesses.
"""
from collections import Counter
from pathlib import Path
import argparse
import json
import statistics
import sys

HERE = Path(__file__).resolve().parent
Q4 = HERE.parent / "Q4-repeatability"
sys.path.insert(0, str(Q4))
from chronological_persistence import digest, job_index, read, registry, run_input

HARNESS = {"Simple": "simple-agent", "Pi": "pi-agent-session", "Codex": "codex-sdk"}
MODES = {"ZeroShot": 200, "Modeling": 500}
SHARED_FIELDS = ("ordered_identity_sha256", "task_instruction_sha256", "evidence_projection",
                 "seed", "size", "paper_sample", "dataset", "execution_topology", "network_policy",
                 "signal_identity_policy", "signal_metadata_proof_sha256")


def calculate(jobs):
    selected = {}
    audit = {(name.split()[1], mode): rows
             for name, mode, _, _, rows in registry() if name.startswith("Luna ")}
    new_doc = Q4 / "simple-provider-block-v1-results.json"
    new = read(new_doc)["runs"]
    for mode, n in MODES.items():
        for h, harness in HARNESS.items():
            for r in (1, 2, 3):
                key = mode[0] + str(r)
                after = h == "Simple" and key in new
                path = new_doc if after else Q4 / f"{mode.lower()}-{h.lower()}-r{r}{'-replacement' if h == 'Codex' else ''}.json"
                d = new[key] if after else read(path)
                job = d.get("job_id", d.get("job"))
                m = d["metrics"]
                ident = d["identity"]
                native_task = f"copy_trading_{mode.lower()}"
                assert ident["configuration"] == f"benchmarks/{native_task}/{harness}+GPT-6-Luna-Medium/config.json"
                assert d["task"] == native_task and d.get("model", "gpt-6-luna") == "gpt-6-luna"
                assert ident["seed"] == 42 and ident["size"] == n and ident["paper_sample"]
                assert ident["evidence_projection"] == "full" and m["scored_cases"] == n
                assert ident["execution_topology"] == "two-agents-shared-mcp"
                if after:
                    assert d["provider_blocked"]["count"] == 0
                    assert ident["provider_block_policy"] in ("explicit-provider-block-v1", "explicit-provider-block-v1-stop-persistent")
                else:
                    assert "native_complete" in d["status"]
                ledger_path = "private/decisions.json" if mode == "ZeroShot" else "private/mcp-evidence/ledger/decisions.jsonl"
                ledger_sha = d["artifact_hashes"][ledger_path]
                assert audit[h, mode][r-1] == (job, ledger_sha)
                selected[mode, h, r] = (path, key if after else None, d, job, ledger_sha)

    assert len({job for _, _, _, job, _ in selected.values()}) == 18
    paths = job_index(jobs, {job for _, _, _, job, _ in selected.values()})
    results = {}
    for mode, n in MODES.items():
        meta, decisions, same = {}, {}, {}
        base_ids = None
        for h in HARNESS:
            for r in (1, 2, 3):
                path, key, d, job, ledger_sha = selected[mode, h, r]
                ids, _, follow, status, _, roster_sha, _ = run_input(paths[job], mode, ledger_sha)
                assert len(ids) == n and len(set(ids)) == n
                assert sum(follow) == d["metrics"]["followed_cases"]
                roster_path = "private/roster.json" if mode == "ZeroShot" else "private/roster/roster.json"
                assert roster_sha == d["artifact_hashes"][roster_path]
                if base_ids is None:
                    base_ids = ids
                assert ids == base_ids, "Original native ordered physical source identity differs"
                shared = {k: d["identity"][k] for k in SHARED_FIELDS}
                if not same:
                    same = shared
                assert shared == same, "Shared source/condition fields differ"
                decisions[h, r] = follow
                meta[h, r] = {
                    "job": job, "source_report": f"experiments/Q4-repeatability/{path.name}",
                    "source_report_sha256": digest(path), "source_run_key": key,
                    "ledger_sha256": ledger_sha, "roster_sha256": roster_sha,
                    "provider_policy": d["identity"].get("provider_block_policy", "original"),
                    "status_counts": status,
                    "source_sha256": d["identity"]["source_sha256"],
                    "mcp_source_sha256": d["identity"]["mcp_source_sha256"],
                    "metrics": d["metrics"],
                }
        rounds = {}
        for r in (1, 2, 3):
            values = [decisions[h, r] for h in HARNESS]
            groups = Counter("".join("1" if v else "0" for v in item) for item in zip(*values, strict=True))
            assert sum(groups.values()) == n
            rounds[f"R{r}"] = {
                "runs": {h: meta[h, r] for h in HARNESS},
                "joint": {"arms": [h.lower() for h in HARNESS],
                          "groups": {k: {"count": v} for k, v in sorted(groups.items())}},
                "all_three_agreement_count": groups["000"] + groups["111"],
            }
        summary = {}
        for h in HARNESS:
            all_runs = [meta[h, r] for r in (1, 2, 3)]
            pnl = [x["metrics"]["realized_pnl_usd"] for x in all_runs]
            follows = [x["metrics"]["followed_cases"] for x in all_runs]
            summary[h] = {"mean_pnl_usd": statistics.mean(pnl), "population_sd_pnl_usd": statistics.pstdev(pnl),
                          "mean_follow_rate_pct": statistics.mean(follows)*100/n,
                          "min_followed": min(follows), "max_followed": max(follows),
                          "policy_mixed": len({x["provider_policy"] for x in all_runs}) > 1}
        results[mode] = {"cases": n, "shared_identity_fields": same,
                         "rounds": rounds, "three_repeat_descriptive_summary": summary}

    return {"schema": "q2-q4-cross-harness-repetition-panels-v1",
            "scope": "18 already completed Luna Medium Q4 slots (9 per task), reused without inference; the earlier Q2 full-core results remain separate.",
            "interpretation": "Exact same ordered source cases, prompt, model, seed, full evidence and shared-MCP topology within each task. Round labels come from Q4, not synchronized cross-harness treatment assignments. Source revisions/observed peer timing differ; Simple has mixed policy across rounds, including one scored ZeroShot R1 timeout and zero provider blocks in its new-policy slots. Joint counts and means are descriptive observed actions/economics, not causal estimates or new independent inference.",
            "tasks": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(calculate(args.jobs), indent=2, sort_keys=True))
