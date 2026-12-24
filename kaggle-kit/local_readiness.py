"""Operator-only worker for the Kit's no-model local readiness mode."""
import asyncio
from contextlib import suppress
from importlib.metadata import version
import json
from pathlib import Path
import sys
from time import monotonic


ROOT = Path(__file__).resolve().parents[1]
MCP_TOOLS = ("token_metadata", "timing_entry_context")
COUNT = 200
SEED = 42
SCHEDULER_TICK = 0.05
PINNED = {"pyarrow": "26.0.1", "mcp": "1.30.0"}


def no_network(event, _args):
    if event in {"socket.bind", "socket.connect", "socket.getaddrinfo",
                 "socket.gethostbyname", "socket.gethostbyaddr"}:
        raise RuntimeError("Local readiness does not use networking")


async def time_tool_calls(task, sample):
    from mcp.shared.memory import create_connected_server_and_client_session
    from tasks.copy_trading_zeroshot.mcp.server import create_server

    async def tick():
        # Some local runtimes don't wake the selector for cross-thread callbacks.
        # An in-loop timer wakes it without modifying the native MCP worker.
        while True:
            await asyncio.sleep(SCHEDULER_TICK)

    wake = asyncio.create_task(tick())
    timings = {}
    try:
        server = create_server(task, sample, "timing", allow_reply_text=False)
        async with create_connected_server_and_client_session(server) as client:
            for tool in MCP_TOOLS:
                before = monotonic()
                result = await client.call_tool(tool, {})
                elapsed = round(monotonic() - before, 6)
                body = result.structuredContent
                rows = body.get("rows") if isinstance(body, dict) else None
                if result.isError or not isinstance(rows, list) or len(rows) != 1:
                    break
                timings[tool] = elapsed
    finally:
        wake.cancel()
        with suppress(asyncio.CancelledError):
            await wake
    if len(timings) != len(MCP_TOOLS):
        raise ValueError("A canonical evidence page was not available")
    return timings


def checked_local_input(dataset, task_dataset):
    from mount import resolve_mount
    from tasks.copy_trading_zeroshot import CopyTrading
    from tasks.copy_trading_zeroshot.queue import task_queue
    from tasks.copy_trading_zeroshot.release import verify_cohort_data

    shared, task_root = resolve_mount(dataset, task_dataset, local=True)
    task = CopyTrading.from_dataset(shared, task_dataset=task_root)
    rows = task_queue(task, seed=SEED, count=COUNT, paper_only=True)
    verify_cohort_data(task, rows, COUNT)
    sample = rows[0]
    if task.evaluation.paper_membership(sample["sample_id"]) is not True:
        raise ValueError("Expected the first paper-only sample")
    return shared, task_root, task, sample


def replay_first(shared, task_root, task, sample):
    from tasks.copy_trading_zeroshot import CopyTrading
    from tasks.copy_trading_zeroshot.score_run import replay_issued

    # The scorer requires exactly one decision for every issued row. Issue
    # only the already proven first row into a new trusted evaluator.
    sample_id = sample["sample_id"]
    group, offset, _ = task.evaluation.issued[sample_id]
    score_task = CopyTrading.from_dataset(shared, task_dataset=task_root)
    if score_task.evaluation.issue_direct(group, offset, sample_id) != sample:
        raise ValueError("The first paper sample changed before replay")
    metrics, _ = replay_issued(score_task.evaluation, [(sample_id, True)])
    if metrics["scored_cases"] != 1 or metrics["followed_cases"] != 1:
        raise ValueError("Expected one fixed Follow replay")
    return metrics


def measure(commit, dataset, task_dataset):
    if any(version(name) != pin for name, pin in PINNED.items()):
        raise ValueError("Use the pinned local dependencies")
    import anyio
    from tasks.copy_trading_zeroshot.release import COHORTS, dataset_identity
    from tasks.copy_trading_zeroshot.score_run import SCORING

    start = monotonic()
    shared, task_root, task, sample = checked_local_input(dataset, task_dataset)
    preflight = round(monotonic() - start, 6)
    calls = anyio.run(time_tool_calls, task, sample)
    score_start = monotonic()
    metrics = replay_first(shared, task_root, task, sample)
    return {
        "kind": "local-readiness", "code_commit": commit, "dataset": dataset_identity(),
        "queue": {"seed": SEED, "count": COUNT, "paper_only": True,
                  "ordered_ids_sha256": COHORTS[COUNT][1], "point_in_time_sha256": COHORTS[COUNT][2]},
        "ordinal": 1, "fixed_follow": True, "scoring_protocol": SCORING,
        "model_calls": 0, "metrics": metrics,
        "seconds": {"preflight": preflight, "mcp": calls,
                    "scoring": round(monotonic() - score_start, 6),
                    "total": round(monotonic() - start, 6)},
    }


if __name__ == "__main__":
    sys.path[:0] = [str(ROOT), str(ROOT / "kaggle-kit")]
    sys.addaudithook(no_network)
    try:
        commit, dataset, *extra = sys.argv[1:]
        if len(extra) > 1 or Path("/kaggle/input").is_dir():
            raise ValueError("Expected an authorized local Kit worker")
        result = measure(commit, dataset, extra[0] if extra else None)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
    except Exception:
        sys.exit("Local readiness input, evidence, or replay check failed.")
