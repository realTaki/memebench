"""Trusted evaluator: convert one full private ledger to public aggregates."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import subprocess

from jsonschema import Draft202012Validator

from .benchmark import Evaluation
from .inputs import MountError, input_path
from .queue import task_queue

SCHEMA_VERSION = "memebench.copy_trading.contribution.v1"
PREDICTION = "follow-bool-v1"
SCORING = "wallet-coin-replay-gross-buy-v1"
FIELDS = ("sample_id", "gross_buy_cost_usd", "gross_sell_proceeds_usd",
          "net_swap_cashflow_usd", "first_trade", "replay_status")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCHEMA = json.loads((HERE / "results.schema.json").read_text())


class ScoreError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise ScoreError(message)


def unique_object(items):
    x = dict(items)
    require(len(x) == len(items), "Duplicate JSON keys")
    return x


def load_json(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def check_configuration(meta):
    commit = meta["code_commit"]
    rel = Path(meta["configuration"]["path"])
    # A site/report-only commit can land during a long native trial; the
    # declared source is still exact if the evaluator and config tree match.
    changed=set(subprocess.check_output(["git","diff","--name-only",commit,"--",
        "tasks/copy_trading_zeroshot","tasks/_harbor","tasks/input_releases.py",str(rel)],cwd=ROOT,text=True).splitlines())
    # The sealed trial has its own pinned evaluator and model image. Repairing
    # host-only container orchestration or writing its offline test receipt
    # must not invalidate timely, independently verified native decisions.
    host_only={"tasks/_harbor/job_session.py","tasks/_harbor/tests/run_shared.sh",
               "tasks/_harbor/tests/shared-qualification.json","tasks/_harbor/run_shared.sh",
               "tasks/_harbor/image_inputs.py"}
    # These reviewed obsolete host/participant entry points cannot affect grading.
    host_only.update("tasks/copy_trading_zeroshot/"+f for f in
        ("agent/runner.py","agent/__main__.py","agent/requirements-oauth.txt",
         "agent/auth.py","agent/transport.py","runtime/launch.py",
         "run_coin_agent.py","run_wallet_agent.py","run_timing_agent.py"))
    scoring_file="tasks/copy_trading_zeroshot/score_run.py"
    if scoring_file in changed:
        import ast
        def scoring_ast(text):
            tree=ast.parse(text)
            tree.body=[node for node in tree.body if not isinstance(node,ast.FunctionDef) or node.name!="check_configuration"]
            return ast.dump(tree)
        original=subprocess.check_output(["git","show",commit+":"+scoring_file],cwd=ROOT,text=True)
        require(scoring_ast(original)==scoring_ast(Path(__file__).read_text()),
                "Scoring code differs from the declared source")
        changed.remove(scoring_file)
    runner_file="tasks/_harbor/run.py"
    if runner_file in changed:
        import ast
        def runner_ast(text):
            tree=ast.parse(text)
            guard=ast.dump(ast.parse("mcp_commit!=commit",mode="eval").body)
            archive_only={ast.dump(ast.parse(line).body[0]) for line in
                ("from image_inputs import participant_sources","agent_inputs = participant_sources(agent_inputs)")}
            tree.body=[node for node in tree.body
                       if (not isinstance(node,ast.If) or ast.dump(node.test)!=guard)
                       and ast.dump(node) not in archive_only]
            return ast.dump(tree)
        original=subprocess.check_output(["git","show",commit+":"+runner_file],cwd=ROOT,text=True)
        require(runner_ast(original)==runner_ast((ROOT/runner_file).read_text()),
                "Native runner differs outside the shared-evaluator source check")
        changed.remove(runner_file)
    require(not [f for f in changed if f not in host_only and not f.endswith(".md")],
            "Checked-out evaluator or model configuration differs from the declared source")
    require(not rel.is_absolute() and ".." not in rel.parts and not str(rel).startswith("-"),
            "Configuration must be a publication-safe relative repository path")
    mode = subprocess.check_output(["git", "ls-tree", commit, "--", str(rel)], cwd=ROOT, text=True, stderr=subprocess.DEVNULL)
    require(mode.startswith(("100644 blob ", "100755 blob ")), "Configuration is not a tracked regular file")
    blob = subprocess.check_output(["git", "show", f"{commit}:{rel}"], cwd=ROOT, stderr=subprocess.DEVNULL)
    require(hashlib.sha256(blob).hexdigest() == meta["configuration"]["sha256"],
            "Configuration hash does not match the pinned commit")


def evaluate(data, decisions, meta, *, task_dataset=None, release_commit=None):
    require(set(meta).isdisjoint({"metrics"}), "Input metadata must not contain metrics")
    validator = Draft202012Validator(SCHEMA)
    sample = {**meta, "metrics": {"scored_cases": 1, "followed_cases": 0, "gross_buy_usd": 0,
                                  "realized_pnl_usd": 0, "return_pct": None}}
    require(validator.is_valid(sample), "Metadata does not match results.schema.json")
    q = meta["queue"]
    require(meta["protocol"] == {"prediction": PREDICTION, "scoring": SCORING,
                                  "web_search": False, "point_in_time_tools": True},
            "Wrong prediction, scoring or evidence protocol")
    require(1 <= q["count"] <= 10_000, "Invalid queue size")
    check_configuration(meta)
    if release_commit is not None:
        from .harbor_batch import verify_resume_revision
        verify_resume_revision(release_commit,meta["code_commit"])
    from .release import dataset_identity, ranked, receipt, verify_files
    from .mcp._data._history_layout import dataset_directory
    proof = None
    if ranked(q["seed"], q["count"], q["paper_only"]):
        require(meta["dataset"] == dataset_identity(),
                "This cohort requires the current dataset; rescore archives at their original commit")
        try:
            verify_files(dataset_directory(data), task_dataset)
        except MountError as exc:
            raise ScoreError(str(exc)) from None
        proof = receipt(release_commit or meta["code_commit"], q["count"])
    ev = Evaluation.from_dataset(data, task_dataset=task_dataset)
    require(ev.x is ev.y and set(FIELDS) <= set(ev.x.schema_arrow.names),
            "Economic scoring requires a canonical replay-ready dataset")
    roster = task_queue(ev, seed=q["seed"], count=q["count"], paper_only=q["paper_only"])
    require(len(decisions) == len(roster), "Ledger must cover the complete pinned queue")
    issued = []
    for ordinal, (item, decision) in enumerate(zip(roster, decisions), 1):
        require(isinstance(decision, dict) and type(decision.get("item")) is int and
                decision["item"] == ordinal and decision.get("sample_id") == item["sample_id"],
                f"Ledger does not match the pinned queue at item {ordinal}")
        require(decision.get("release") == proof,
                f"Item {ordinal} belongs to another release, count or checkout")
        status, follow = decision.get("status"), decision.get("follow")
        require((status == "answered" and type(follow) is bool) or
                (status in ("timeout","no_answer") and follow is False),
                f"Item {ordinal} has an unresolved execution failure; non-answers/timeouts must be explicit skips")
        if "auth_mode" in decision:
            require(decision["auth_mode"] == meta["system"]["auth_mode"],
                    f"Authentication mode mismatch at item {ordinal}")
        issued.append((item["sample_id"], follow))
    metrics, replay = replay_issued(ev, issued)
    out = {**meta, "metrics": metrics}
    require(validator.is_valid(out), "Generated result violates the publication schema")
    return out, replay


def replay_issued(ev, decisions):
    """Replay every issued ID exactly once; callers pin the queue and validate the run."""
    require(decisions and len(decisions) == len(ev.issued)
            and {sid for sid, _ in decisions} == set(ev.issued), "Incomplete or duplicate decisions")
    ranges = defaultdict(list)
    for ordinal, (sid, follow) in enumerate(decisions):
        group, offset, _ = ev.issued[sid]
        ranges[group].append((offset, sid, follow, ordinal))
    ordered = [None] * len(decisions)
    for group, members in ranges.items():
        table = ev.x.read_row_group(group, columns=list(FIELDS))
        rows = table.take([t[0] for t in members]).to_pylist()
        for (_, sid, follow, ordinal), row in zip(members, rows, strict=True):
            ordered[ordinal] = (sid, follow, row)
    return replay_metrics(ordered)


def replay_metrics(records):
    """Score ordered (issued ID, follow, reconciled row) triples, not a release receipt.

    Only evaluate() verifies dataset and checkout identity, queue coverage and status.
    """
    buys, values, replay = [], [], []
    for sid, follow, row in records:
        require(type(follow) is bool, "Expected Boolean follow decision")
        require(row["sample_id"].hex() == sid and row["replay_status"] == "reconciled",
                "A queue item is not replayable under the pinned scoring rule")
        first = row["first_trade"]["amount_usd"]
        gross, sell, pnl = (row[k] for k in ("gross_buy_cost_usd", "gross_sell_proceeds_usd",
                                            "net_swap_cashflow_usd"))
        require(all(type(x) in (int, float) and math.isfinite(x) for x in (first, gross, sell, pnl))
                and first > 0 and gross >= first * (1 - 1e-8) and sell >= 0
                and math.isclose(sell - gross, pnl, rel_tol=1e-8, abs_tol=1e-7),
                "Invalid replay economics")
        replay.append({
            "invested_usd": gross / first if follow else 0.0,
            "pnl_usd": pnl / first if follow else 0.0,
            "if_follow_invested_usd": gross / first,
            "if_follow_pnl_usd": pnl / first,
        })
        if follow:
            buys.append(gross / first)
            values.append(pnl / first)
    invest, pnl = math.fsum(buys), math.fsum(values)
    return {
        "scored_cases": len(replay), "followed_cases": len(buys),
        "gross_buy_usd": invest, "realized_pnl_usd": pnl,
        "return_pct": 100 * pnl / invest if invest else None}, replay


def aggregate(data, decisions, meta, *, task_dataset=None):
    return evaluate(data, decisions, meta, task_dataset=task_dataset)[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--task-dataset", type=Path, help="Separate read-only task dataset containing examples.parquet")
    p.add_argument("--ledger", type=Path, required=True, help="Private normalized JSONL with one outcome per queue item")
    p.add_argument("--metadata", type=Path, required=True, help="Matching results.schema.json fields except metrics")
    p.add_argument("--output", type=Path, default=Path("results.json"))
    p.add_argument("--case-results-output", type=Path,
                   help="Optional JSONL, one result per example without sample IDs")
    p.add_argument("--report-output", type=Path,
                   help="Optional Markdown report with latency, cost, tool counts and coverage")
    a = p.parse_args()
    try:
        input_path(a.dataset)
        with input_path(a.metadata).open("rb") as f:
            raw = f.read(65_537)
        require(len(raw) <= 65_536, "Metadata exceeds the receipt limit")
        meta = load_json(raw)
        rows = []
        with input_path(a.ledger).open("rb") as f:
            while line := f.readline(65_537):
                require(len(line) <= 65_536 and len(rows) < 10_000, "Ledger exceeds the receipt limits")
                if line.strip():
                    rows.append(load_json(line))
        result, replay = evaluate(a.dataset, rows, meta, task_dataset=a.task_dataset)
        outputs = {a.output: json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"}
        names = [x for x in (a.output, a.case_results_output, a.report_output) if x is not None]
        require(len({p.resolve() for p in names}) == len(names), "Use distinct result and report files")
        require(all(p.parent.is_dir() and not p.exists() and not p.is_symlink() for p in names),
                "Result output unavailable or already exists")
        if a.case_results_output or a.report_output:
            from .run_metrics import build_report, render_markdown
            rates = json.loads((HERE / "api_reference_rates.json").read_text())
            details = build_report(result, rows, replay, rates)
            if a.case_results_output:
                outputs[a.case_results_output] = "".join(
                    json.dumps(row, separators=(",", ":"), sort_keys=True, allow_nan=False) + "\n"
                    for row in details["cases"])
            if a.report_output:
                outputs[a.report_output] = render_markdown(result, details)
        for path, encoded in outputs.items():
            with path.open("x", encoding="utf-8") as f:
                f.write(encoded)
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        # Error with fixed categories; report no metadata, sample fields, tokens or model output.
        if isinstance(exc, (ScoreError, MountError)):
            p.exit(1, f"Scoring stopped: {exc}\n")
        p.exit(1, "Scoring stopped: input, configuration or output unavailable\n")


if __name__ == "__main__":
    main()
