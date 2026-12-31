#!/usr/bin/env python3
"""Refresh/verify the descriptive Q4 repeat overlay from qualified native reports.

The homepage's official 24 runs remain untouched. Only explicitly registered
same-condition triplets enter this overlay; no model calls, pooled controls,
mixed-policy Simple triplets or peer-excluded Codex runs.
"""
import argparse
import hashlib
import html
import json
import math
from pathlib import Path
import re

from token_metrics import token_data

Q4 = Path("experiments/Q4-repeatability")
GROUPS = (
    ("luna-pi-zero", "ZeroShot", "Pi", "pi-zero-triplet.json", "zeroshot-pi-r{}.json"),
    ("luna-codex-zero", "ZeroShot", "Codex", "codex-zero-strict-triplet.json", "zeroshot-codex-r{}-replacement.json"),
    ("luna-pi-modeling", "Modeling", "Pi", "pi-modeling-triplet.json", "modeling-pi-r{}.json"),
    ("luna-codex-modeling", "Modeling", "Codex", "codex-modeling-strict-triplet.json", "modeling-codex-r{}-replacement.json"),
)
FIELDS = ("scored_cases", "followed_cases", "gross_buy_usd", "realized_pnl_usd", "return_pct")
HARNESSES = {"Pi": "pi-agent-session", "Codex": "codex-sdk", "Simple Agent": "simple-agent"}
BLOCK = re.compile(r'(?s)(<!-- repeat-metrics:start -->).*?(<!-- repeat-metrics:end -->)')


def read(repo, path):
    raw = (repo / Q4 / path).read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def same_metrics(a, b):
    return all(a[key] == b[key] for key in FIELDS)


def row(label, source, sha, job, metrics, token, time, cost=None):
    n, copied, invested, pnl, roi = (metrics[k] for k in FIELDS)
    i, o, c, m, scope = token
    assert n in (200, 500) and 0 <= copied <= n
    assert invested >= 0 and math.isfinite(pnl) and math.isfinite(time) and time >= 0
    assert roi is None or math.isfinite(roi)
    assert all(type(v) is int for v in (i, o, c, m)) and i+o > 0 and 0 <= c <= m <= i
    assert cost is None or math.isfinite(cost) and cost >= 0
    return {
        "repeat": label, "source": str(Q4 / source), "source-sha256": sha, "job": job,
        "cases": n, "copied": copied, "invested": invested, "pnl": pnl, "roi": roi,
        "time": time, "cost": cost, "token-input": i, "token-output": o,
        "token-cached": c, "token-cache-metered": m, "token-scope": scope,
    }


def group(key, task, harness, model, condition, summary, sha, rows):
    assert len(rows) == 3 and [r["repeat"] for r in rows] == ["R1", "R2", "R3"]
    assert len({r["job"] for r in rows}) == 3
    assert {r["cases"] for r in rows} == {200 if task == "ZeroShot" else 500}
    assert len({r["token-scope"] for r in rows}) == 1
    return {
        "attrs": {"repeat-group": key, "task": task, "harness": harness, "model": model,
                  "condition": condition, "summary": str(Q4 / summary), "summary-sha256": sha},
        "runs": rows,
    }


def load_groups(repo):
    groups = []
    for key, task, harness, summary, pattern in GROUPS:
        triplet, sha = read(repo, summary)
        cond = triplet["condition"]
        assert triplet["experiment"] == "Q4-repeatability"
        assert triplet["model"] == "gpt-6-luna" and triplet["harness"] == HARNESSES[harness]
        assert cond["seed"] == 42 and cond["paper_sample"] and len(cond["repetitions"]) == 3
        assert cond["peer_load_policy"]["mode"] == "paired" and cond["evidence_projection"] == "full"
        assert len(triplet["repetitions"]) == len(triplet["receipt_hashes"]) == 3
        rows = []
        for k, (metrics, receipt) in enumerate(zip(triplet["repetitions"], triplet["receipt_hashes"]), 1):
            source = pattern.format(k)
            r, h = read(repo, source)
            assert r["model"] == triplet["model"] and r["harness"] == triplet["harness"] and r["task"] == triplet["task"]
            assert r["repetition"] == k and r["status"].startswith("native_complete")
            if harness == "Codex":
                assert r["status"].endswith(f"strict_qualified_R{k}")
            else:
                assert "frozen_identity" in r["status"]
            # Compare scientific frozen fields, not per-run admission or code-commit timestamps.
            for field, value in cond.items():
                if field not in ("peer_load_policy", "repetitions"):
                    assert r["identity"][field] == value, (source, field)
            qualified = cond["repetitions"][k-1]
            assert qualified["repetition"] == k and qualified["job"] == r["job_id"]
            assert qualified["fresh_context"] and qualified["fresh_mcp_and_workspace"] and not qualified["reused_core_run"]
            assert r["job_id"] == receipt["job"] and r["ledger_sha256"] == receipt["ledger_sha256"]
            assert r["batch_sha256"] == receipt["batch_sha256"] and r["usage"] == receipt["usage"]
            assert same_metrics(r["metrics"], metrics)
            if task == "ZeroShot":
                usage = r["observations"]["selected_all_scored_usage"]
                time = r["observations"]["selected_time_per_task_seconds"]
            else:
                usage = r["verified_modeling"]["provider_usage"]
                time = r["verified_modeling"]["time"]["live_seconds"] / metrics["scored_cases"]
            assert usage["meter_files_missing"] == 0 and usage["usage"] == r["usage"]
            token = token_data(usage)
            rows.append(row(f"R{k}", source, h, r["job_id"], metrics, token, time,
                            r["reference_api_equivalent_cost"]["usd"] * 100 / metrics["scored_cases"]))
        groups.append(group(key, task, harness, "GPT-6 Luna", "Q4 strict paired · original policy", summary, sha, rows))

    summary = "terra-simple-modeling-solo-results.json"
    s, sha = read(repo, summary)
    assert s["model"] == "gpt-6.1-terra" and s["reasoning_effort"] == "medium"
    assert s["seed"] == 42 and s["size"] == 500 and s["verified_repeats"] == s["registered_repeats"] == 3
    assert s["peer_load_policy"]["mode"] == "solo" and set(s["runs"]) == {"R1", "R2", "R3"}
    rows = []
    for label in ("R1", "R2", "R3"):
        r = s["runs"][label]
        assert r["frozen_condition_sha256"] == s["frozen_condition_sha256"]
        assert r["identity"]["evidence_projection"] == "full"
        assert r["provider_block_policy"] == "explicit-provider-block-v1-stop-persistent"
        assert r["actual_execution"]["actual_benchmark_peer_count"] == 0 and r["actual_execution"]["native_complete_exit"] == 0
        u = r["native_meter_receipt"]
        token = token_data({"meter_files_present": 1, "usage": u})
        assert token[:3] == tuple(r["meter"][k] for k in ("input_tokens", "output_tokens", "cached_input_tokens"))
        rows.append(row(label, summary, sha, r["job"], r["metrics"], token, r["time"]["live_seconds"] / 500))
    groups.append(group("terra-simple-modeling", "Modeling", "Simple Agent", "GPT-6.1 Terra",
                        "Q4 prospective solo · persistent STOP policy", summary, sha, rows))

    summary = "terra-pi-codex-modeling-solo-results.json"
    s, sha = read(repo, summary)
    assert s["verified_completed_slots"] == s["planned_slots"] == 6
    for harness in ("Pi", "Codex"):
        runs, triplet = s["runs"][harness], s["triplets"][harness]
        assert set(runs) == {"R1", "R2", "R3"} and triplet["cases"] == 500
        rows = []
        for label in ("R1", "R2", "R3"):
            r = runs[label]
            assert r["policy"] == "explicit-provider-block-v1-stop-persistent"
            assert r["job"] == triplet["repeats"][label]["job"] and same_metrics(r["metrics"], triplet["metrics"][label])
            u = r["native_usage"]
            i, o, c = (u[k] for k in ("input_tokens", "output_tokens", "cached_input_tokens"))
            assert u["total_tokens"] == i+o and math.isclose(r["tokens_per_task"], (i+o)/500)
            assert math.isclose(r["native_input_cache_hit_rate"], c/i, rel_tol=1e-12)
            # This published native meter defines its cache rate over all reported input.
            token = i, o, c, i, "sdk-turn" if harness == "Codex" else "terminal"
            rows.append(row(label, summary, sha, r["job"], r["metrics"], token, r["live_seconds_per_task"]))
        groups.append(group(f"terra-{harness.lower()}-modeling", "Modeling", harness, "GPT-6.1 Terra",
                            "Q4 prospective solo · persistent STOP policy", summary, sha, rows))

    assert len(groups) == 7 and len({r["job"] for g in groups for r in g["runs"]}) == 21
    return groups


def attrs(values):
    return "".join(f' data-{k}="{html.escape("" if v is None else str(v), quote=True)}"' for k, v in values.items())


def markup(groups):
    out = ['<!-- repeat-metrics:start -->', '      <div id="repeat-runs" hidden>']
    for g in groups:
        out.append('        <div' + attrs(g["attrs"]) + '>')
        for r in g["runs"]:
            out.append('          <span' + attrs(r) + '></span>')
        out.append('        </div>')
    out.extend(['      </div>', '      <!-- repeat-metrics:end -->'])
    return "\n".join(out)


def refresh(page, repo):
    groups = load_groups(repo)
    result, count = BLOCK.subn(lambda _: markup(groups), page)
    assert count == 1, "Expected exactly one repeat overlay data block"
    return result, groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--html", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    site = args.html or args.repo / "site/index.html"
    old = site.read_text()
    expected, groups = refresh(old, args.repo)
    if args.write:
        site.write_text(expected)
    elif expected != old:
        raise SystemExit("Repeat overlay out of sync with qualified native reports")
    print(f"Verified {len(groups)} distinct formal repeat groups / 21 native runs; primary scores unchanged.")


if __name__ == "__main__":
    main()
