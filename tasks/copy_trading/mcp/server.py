"""Trusted MCP service for one modern decision and one role."""
import json
import re

import anyio
from jsonschema import Draft202012Validator, FormatChecker
from mcp import types
from mcp.server import Server
from mcp.server.lowlevel.helper_types import ReadResourceContents
from mcp.shared.exceptions import McpError
from pydantic import AnyUrl

from ..agent.contract import bind_role_tools
from .chart_diagnostics import chart_error_category

OBSERVATION_URI = "memebench://case/observation"
MAX_CALLS = 24
MAX_PAGE_BYTES = 3_300_000
_DENIED = {"sample_id", "label", "labels", "profitable", "outcome", "net_swap_cashflow_usd",
           "is_paper_sample", "paper_split", "case_hash", "paper_row_key", "correct", "real_label"}
# Keep prompt bytes stable across worker processes and Python hash seeds.
_OBSERVATION = ("first_buy_block_id", "first_buy_timestamp")
_TRADE = ("amount_usd", "quote_amount", "quote_token", "token_quantity", "unit_price_usd")


def safe_observation(user):
    """Keep the native role guidance; project the triggering trade without row IDs."""
    guidance, marker, encoded = user.rpartition("\nObservation: ")
    if not marker:
        raise ValueError("Modern task did not return its standard case prompt")
    entry = json.loads(encoded)
    data = {k: entry[k] for k in _OBSERVATION if k in entry}
    trade = entry["first_trade"]
    data["first_trade"] = {k:trade[k] for k in _TRADE if k in trade}
    return guidance+marker+json.dumps(data, ensure_ascii=False, allow_nan=False)


def _check_output(value):
    if isinstance(value,dict):
        if value.keys() & _DENIED:
            raise ValueError("Non-evidence output")
        for item in value.values():
            _check_output(item)
    elif isinstance(value,(list,tuple)):
        for item in value:
            _check_output(item)


def deny(phase, kind="rejected", chart_category=None):
    diagnostic = {"phase": phase, "kind": kind}
    if chart_category is not None:
        diagnostic["chart_category"] = chart_category
    return types.CallToolResult(content=[types.TextContent(type="text", text="Tool request unavailable or not permitted.")],
                                isError=True,
                                _meta={"memebench_tool_error": diagnostic})


def create_server(task, sample, role, *, allow_reply_text=False, run_binding=None, chart_diagnostics=False,
                  record_call=None):
    """Bind a trusted issued sample with existing task/role policy, not client input."""
    def capture(*,system,user,tools):
        return system,safe_observation(user),bind_role_tools(role,tools,allow_reply_text=allow_reply_text)
    system,user,tools=task.run_with_tool(capture,sample,role=role)
    specs = {s["name"]:s for s in tools.tool_schemas}
    validators={k:Draft202012Validator(s["input_schema"],format_checker=FormatChecker()) for k,s in specs.items()}
    registered = [
        types.Tool(name=s["name"],description=s["description"],inputSchema=s["input_schema"],
                   annotations=types.ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                                     idempotentHint=True, openWorldHint=False))
        for s in specs.values()
    ]
    observation=dict(role=role,system=system,user=user,allow_reply_text=allow_reply_text)
    if run_binding is not None:
        if not isinstance(run_binding,str) or not re.fullmatch("[A-Za-z0-9_-]{16,128}",run_binding):
            raise ValueError("Invalid trusted run binding")
        observation["run_binding"]=run_binding
    observation=json.dumps(observation,ensure_ascii=False)
    server=Server("memebench-modern")
    calls=0
    # Share one case reader/cache per server; let independent servers run in parallel.
    tool_limiter = anyio.CapacityLimiter(1)

    @server.list_tools()
    async def list_tools():
        return registered

    @server.list_resources()
    async def list_resources():
        return [types.Resource(uri=AnyUrl(OBSERVATION_URI),name="observation",mimeType="application/json")]

    @server.read_resource()
    async def read_resource(uri):
        if str(uri)!=OBSERVATION_URI:
            raise McpError(types.ErrorData(code=types.INVALID_PARAMS,message="Resource unavailable."))
        return [ReadResourceContents(content=observation,mime_type="application/json")]

    @server.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        nonlocal calls
        if record_call is not None:
            record_call(name if name in validators else None)
        if calls>=MAX_CALLS:
            return deny("call_budget")
        if name not in validators:
            return deny("tool_registry")
        calls+=1
        phase="request_size"
        try:
            if len(json.dumps(arguments).encode())>4096:
                return deny(phase)
            phase="schema"
            if not validators[name].is_valid(arguments):
                return deny(phase)
            phase="execute"
            page=await anyio.to_thread.run_sync(lambda: tools(name,**arguments), limiter=tool_limiter)
            phase="output_policy"
            _check_output(page)
            phase="serialize"
            serial=json.dumps(page,ensure_ascii=False,allow_nan=False,default=str)
            if len(serial.encode())>MAX_PAGE_BYTES:
                return deny("page_size")
            return types.CallToolResult(content=[types.TextContent(type="text",text="Read-only evidence page in structuredContent.")],
                                        structuredContent=json.loads(serial))
        except Exception as exc:
            # Fixed type categories only: never exception messages, paths or values.
            kind=type(exc).__name__
            if kind not in {"ValueError", "TypeError", "OverflowError", "TimeoutError", "RuntimeError"}:
                kind="other"
            category = chart_error_category(exc) if chart_diagnostics and name == "token_candlestick_chart" else None
            return deny(phase,kind,category)

    return server
