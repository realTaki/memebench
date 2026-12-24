"""Serve the canonical V2 state machine through stage-bound Harbor MCP sessions."""
import json
import os
import sys
from pathlib import Path
from weakref import WeakKeyDictionary

from mcp import types
from mcp.server import Server


def build_servers(synthetic, persist, response):
    from tasks.copy_trading_modeling.session import Session
    from tasks.copy_trading_modeling.mcp import PROPERTIES, DESCRIPTIONS
    from tasks.copy_trading_modeling.intake import load_roster, resolve_mounts
    from tasks.copy_trading_modeling.fit_data import FitData
    if synthetic:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "kaggle-kit/compatibility"))
        from synthetic_cases import fixture, FakeEvaluation
        _, _, roster, fit = fixture()
        fixture_row = json.loads(Path("/input/shared/fixture.json").read_text())
        money = json.loads(Path("/input/examples/fixture.json").read_text())
        e = fit.events[0]
        fit = FitData(fit.cutoff, fit.before_block, (e._replace(sol_amount=fixture_row["native_amount"]),))
        ev = FakeEvaluation(roster)
        import pyarrow as pa
        rows = ev.table.to_pylist()
        for row in rows:
            row["gross_sell_proceeds_usd"] = money["gross_sell_proceeds_usd"]
            row["net_swap_cashflow_usd"] = money["net_swap_cashflow_usd"]
        ev.table = pa.Table.from_pylist(rows)
        new_session = lambda: Session(roster, fit, ev, "/evidence/ledger")
    else:
        mounts = resolve_mounts("/input/shared","/input/examples",local_fixture=True)
        roster = load_roster(mounts, "/input/roster/roster.json", os.environ["MEME_ROSTER_SHA256"])
        new_session = lambda: Session.from_release(mounts, roster, "/evidence/ledger")
    server, sessions = Server("copy-trading-v2"), WeakKeyDictionary()
    run = None

    def bound():
        nonlocal run
        if run is None:
            run = new_session()
        conn = server.request_context.session
        scope = sessions.setdefault(conn, run.scope())
        return scope, run.tool_names() if scope == run.scope() else ()

    @server.list_tools()
    async def tools():
        _, names = bound()
        return [types.Tool(name=n, description=DESCRIPTIONS[n],
                inputSchema={"type":"object","properties":PROPERTIES[n],
                             "required":list(PROPERTIES[n]),"additionalProperties":False}) for n in names]

    @server.call_tool(validate_input=False)
    async def call(name, args):
        scope, names = bound()
        try:
            if name not in names:
                raise ValueError
            value = run.dispatch_bound(scope, name, args)
            return response(value)
        except (ValueError, OSError, TypeError, KeyError):
            return types.CallToolResult(content=[types.TextContent(type="text", text="Not permitted.")],isError=True)
    def grade():
        if run is None:
            raise ValueError("No replay")
        result = run.score()
        persist(result.pop("metrics"), **result)
    return {"/mcp":server}, grade
