"""One invented case through the real modern MCP server, client and reference runner.

Run from the repository root: python -m tasks.copy_trading_zeroshot.synthetic_example
This walkthrough uses scripted provider responses, not model inference.
"""
import argparse
from functools import partial
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from .agent.contract import ROLE_TOOLS, SHARED_TOOLS
from .agent.mcp_client import with_roles
from .agent.runner import NS, PARENT_NS, PARENT_POLICY, PARENT_OUTCOME3_POLICY, run_parent
from .mcp.schema import tool_specs
from .prediction import BINARY_V1, OUTCOME3_V2, PROTOCOLS

# One deliberately conflicting case: suspicious comments, but positive historical
# wallet returns and an above-threshold first purchase.
SIGNALS = {
    "coin": ("token_comment_bot", "bot_comment_count", 5),
    "wallet": ("wallet_rolling_returns", "mean_return", 1.12),
    "timing": ("timing_amount_quantity", "matched", True),
}


class SyntheticTask:
    """Stand-in for the trusted, dataset-backed task, serving observations only."""
    tool_schemas = tool_specs(SHARED_TOOLS)

    def __init__(self, bot_comments=5):
        self.signals = {**SIGNALS, "coin": (*SIGNALS["coin"][:2], bot_comments)}

    def __call__(self, name, *, limit=100, offset=0, **kwargs):
        rows = [{field: value} for tool, field, value in self.signals.values() if name == tool]
        return {"rows": rows[offset:offset+limit], "count": len(rows), "next_offset": None}

    def run_with_tool(self, callback, sample, *, role):
        return callback(system=role, user="An invented case.\nObservation: " + json.dumps(sample), tools=self)


async def serve(role, binding, bot_comments):
    """Internal entrypoint for each role's stdio subprocess."""
    from mcp.server.stdio import stdio_server
    from .mcp.server import create_server

    sample = {
        "token_address": "So11111111111111111111111111111111111111112",
        "wallet_address": "11111111111111111111111111111111",
        "first_trade": {"amount_usd": 120, "token_quantity": 20_000},
    }
    server = create_server(SyntheticTask(bot_comments), sample, role, run_binding=binding)
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


def call(namespace, name, arguments=None):
    return [{"type": "function_call", "namespace": namespace, "name": name,
             "arguments": json.dumps(arguments or {}), "call_id": name}]


def reply(data):
    return [{"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": json.dumps(data)}]}]


def scripted_provider(body, *, prediction_protocol=BINARY_V1):
    """An offline model substitute; its illustrative rules are not benchmark policy."""
    results = [item["output"] for item in body["input"] if item.get("type") == "function_call_output"]
    outcome3 = prediction_protocol == OUTCOME3_V2
    if body["instructions"].startswith((PARENT_POLICY, PARENT_OUTCOME3_POLICY)):
        if not results:
            return [item for role in SIGNALS for item in call(PARENT_NS, f"ask_{role}", {"prompt": f"Assess {role} signals."})]
        reports = {r["role"]: r for r in map(json.loads, results)}
        # In this example the parent weighs suspicious comments more than the
        # other two positive signals. No host-imposed vote or citation format.
        suspicious = "suspicious" in reports["coin"]["analysis"]
        if outcome3:
            return reply({"outcome": "loss" if suspicious else "profit",
                          "follow": all("positive" in r["analysis"] for r in reports.values())})
        return reply({"prediction": not suspicious})

    role = body["instructions"].splitlines()[0]
    tool, field, _ = SIGNALS[role]
    if not results:
        return call(NS, tool)
    value = json.loads(results[-1][0]["text"])["rows"][0][field]
    signal = "suspicious" if role == "coin" and value >= 3 else "positive"
    return [{"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": f"{field} is {value}, a {signal} signal."}]}]


def scripted_decision(*, prediction_protocol=BINARY_V1, bot_comments=5):
    # A production operator issues the bindings and hosts the scoring data; the
    # agent receives only the corresponding role-specific MCP endpoints.
    with TemporaryDirectory(prefix="memebench-example-") as tmp:
        binding = uuid4().hex
        config = Path(tmp) / "roles.json"
        config.write_text(json.dumps({"roles": {
            role: {"transport": "stdio", "command": sys.executable,
                   "args": ["-m", __spec__.name, "--bridge", role, binding, "--bot-comments", str(bot_comments)]}
            for role in ROLE_TOOLS
        }}), encoding="utf-8")
        config.chmod(0o600)

        async def predict(handles):
            return await run_parent(handles, model="gpt-6-luna", effort="medium",
                                    auth_mode="oauth", prediction_protocol=prediction_protocol,
                                    send=partial(scripted_provider, prediction_protocol=prediction_protocol))

        return with_roles(config, tuple(ROLE_TOOLS), ROLE_TOOLS, predict)


def demo(*, prediction_protocol=BINARY_V1):
    report = scripted_decision(prediction_protocol=prediction_protocol)

    # This invented answer is scored only by the operator, after inference.
    observed_closed_position_usd = -12
    if prediction_protocol == OUTCOME3_V2:
        # The invented example has the fixed answer "loss"; production uses Evaluation.verify_report.
        correct = report["outcome"] == "loss"
    else:
        correct = report["prediction"] == (observed_closed_position_usd > 0)
    print(json.dumps({"example": "synthetic", **report, "correct": correct}, sort_keys=True))


def synthetic_replay():
    """Three invented decisions, then evaluator-only replay. No ranking or model calls."""
    from .score_run import replay_metrics

    follows = [scripted_decision(prediction_protocol=OUTCOME3_V2, bot_comments=n)["follow"]
               for n in (0, 5, 1)]
    # These invented reconciled totals never enter a prompt or a role server.
    outcomes = [(180, 240, 60), (120, 108, -12), (120, 90, -30)]
    records = []
    for i, (follow, (buy, sell, pnl)) in enumerate(zip(follows, outcomes, strict=True)):
        sid = i.to_bytes(16, "big")
        row = dict(sample_id=sid, replay_status="reconciled", first_trade={"amount_usd": 120},
                   gross_buy_cost_usd=buy, gross_sell_proceeds_usd=sell, net_swap_cashflow_usd=pnl)
        records.append((sid.hex(), follow, row))
    metrics, _ = replay_metrics(records)
    print(json.dumps({"example": "synthetic", "ranked": False, "provider": "scripted", **metrics}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bridge", nargs=2, metavar=("ROLE", "BINDING"), help=argparse.SUPPRESS)
    parser.add_argument("--prediction-protocol", choices=PROTOCOLS, default=BINARY_V1)
    parser.add_argument("--bot-comments", type=int, default=5, help=argparse.SUPPRESS)
    parser.add_argument("--replay", action="store_true", help="Run the three-case synthetic economic demo")
    args = parser.parse_args()
    if args.bridge:
        import anyio
        anyio.run(serve, *args.bridge, args.bot_comments)
    elif args.replay:
        synthetic_replay()
    else:
        demo(prediction_protocol=args.prediction_protocol)


if __name__ == "__main__":
    main()
