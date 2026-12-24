"""Issue and score a single evaluator-bound ZeroShot Harbor trial."""
import json
import os
from pathlib import Path
from time import monotonic
from uuid import uuid4

from mcp import types
from mcp.server import Server


def build_servers(fixture, persist, response, first_access):
    from tasks.copy_trading_zeroshot.mcp.server import create_server
    from tasks.copy_trading_zeroshot.score_run import replay_issued, replay_metrics
    if fixture:
        from tasks.copy_trading_zeroshot.synthetic_example import SyntheticTask
        data = json.loads(Path("/input/shared/fixture.json").read_text())
        scoring = json.loads(Path("/input/examples/fixture.json").read_text())
        task, sample = SyntheticTask(data["bot_comments"]), data["sample"]
    else:
        from tasks.copy_trading_zeroshot import CopyTrading
        from tasks.copy_trading_zeroshot.queue import task_queue
        from tasks.copy_trading_zeroshot.release import verify_files
        shared, examples = Path("/input/shared"), Path("/input/examples")
        verify_files(shared, examples)
        task = CopyTrading.from_dataset(shared, task_dataset=examples)
        i = int(os.environ["MEME_CASE"])
        if not 1 <= i <= 200:
            raise ValueError("case must be 1..200")
        sample = task_queue(task, seed=42, count=200, paper_only=True)[i-1]
    binding = uuid4().hex
    roles = {role: create_server(task, sample, role, run_binding=binding) for role in ("coin", "wallet", "timing")}
    decision = Server("copy-trading-zeroshot")
    answer = []

    @decision.list_tools()
    async def tools():
        return [types.Tool(name="submit_follow", description="Seal the Boolean decision for this case.",
                inputSchema={"type":"object","properties":{"follow":{"type":"boolean"}},
                             "required":["follow"],"additionalProperties":False})]

    @decision.call_tool()
    async def call(name, args):
        if answer or name != "submit_follow" or set(args) != {"follow"} or type(args["follow"]) != bool:
            raise ValueError("A single Boolean is required")
        if monotonic() >= first_access[0] + 300:
            raise ValueError("Case expired")
        answer.append((args["follow"], monotonic()-first_access[0]))
        return response({"accepted":True})

    def grade():
        if not answer:
            raise ValueError("Incomplete case")
        follow, elapsed = answer[0]
        if fixture:
            row = {**scoring, "sample_id": bytes.fromhex(scoring["sample_id"])}
            metrics, _ = replay_metrics([(scoring["sample_id"], follow, row)])
        else:
            # The seeded queue issued 200 samples, but this trial grades only its one issued item.
            from types import SimpleNamespace
            ev, sid = task.evaluation, sample["sample_id"]
            metrics, _ = replay_issued(SimpleNamespace(issued={sid:ev.issued[sid]}, x=ev.x), [(sid, follow)])
        persist(metrics, seconds=elapsed)
    return {"/mcp": decision, **{f"/{k}/mcp":v for k,v in roles.items()}}, grade
