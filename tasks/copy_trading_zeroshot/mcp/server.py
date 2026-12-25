"""Trusted MCP service for one modern decision and one role."""
import json
import re
import time
from datetime import datetime,timezone
from uuid import uuid4

import anyio
from jsonschema import Draft202012Validator, FormatChecker, validators
from mcp import types
from mcp.server import Server
from mcp.server.lowlevel.helper_types import ReadResourceContents
from mcp.shared.exceptions import McpError
from pydantic import AnyUrl

from ..agent.contract import bind_role_tools, EvidenceWithheld
from .evidence_projection import ARMS, WITHHELD_RECEIPT, mask_page, mask_initial_metadata
from ..agent.prompts import MODERN_SYSTEM, ROLE_PROMPTS
from .chart_diagnostics import CHART_ARGUMENT_HINTS, chart_error_category
from ._data._history import _cutoff_ticks

# Keep integer parameters identical to the tool implementation: JSON 1.0 is
# parsed as a float and is not silently coerced to an integer argument.
InputValidator = validators.extend(
    Draft202012Validator,
    type_checker=Draft202012Validator.TYPE_CHECKER.redefine("integer", lambda _, value: type(value) is int),
)
INPUT_FORMATS = FormatChecker()

@INPUT_FORMATS.checks("date-time", raises=(ValueError, OverflowError))
def _valid_cutoff_timestamp(value):
    if isinstance(value, str):
        _cutoff_ticks(value, "ns")
    return True

OBSERVATION_URI = "memebench://case/observation"
MAX_PAGE_BYTES = 3_300_000
# Long histories and charts are local artifacts. Ordinary computed summaries
# stay inline unless a page would exceed the pre-existing inline byte ceiling.
FILE_TOOLS = frozenset(("token_history", "token_replies", "token_transfers",
                        "token_ohlcv", "token_candlestick_chart", "wallet_history",
                        "wallet_closed_projects", "wallet_open_positions"))
_DENIED = {"sample_id", "label", "labels", "profitable", "outcome", "net_swap_cashflow_usd",
           "is_paper_sample", "paper_split", "case_hash", "paper_row_key", "correct", "real_label"}
# Keep prompt bytes stable across worker processes and Python hash seeds.
_OBSERVATION = ("token_address", "wallet_address", "first_buy_block_id", "first_buy_timestamp")
_TRADE = ("amount_usd", "quote_amount", "quote_token", "token_quantity", "unit_price_usd")


def safe_observation(user, *, initial_metadata=None, evidence_projection="full"):
    """Keep the native role guidance; project the triggering trade without row IDs."""
    guidance, marker, encoded = user.rpartition("\nObservation: ")
    if not marker:
        raise ValueError("Modern task did not return its standard case prompt")
    entry = json.loads(encoded)
    data = {k: entry[k] for k in _OBSERVATION if k in entry}
    trade = entry["first_trade"]
    data["first_trade"] = {k:trade[k] for k in _TRADE if k in trade}
    if initial_metadata is not None:
        from ._data.initial_token_metadata import INITIAL_METADATA_FIELDS
        _check_output(initial_metadata)
        if "token_address" in initial_metadata and initial_metadata["token_address"] != data.get("token_address"):
            raise ValueError("Initial metadata belongs to another token")
        metadata = {key: initial_metadata[key] for key in INITIAL_METADATA_FIELDS if key in initial_metadata}
        data.update({key: value for key, value in mask_initial_metadata(evidence_projection, metadata).items()
                     if key not in data})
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


def deny(phase, kind="rejected", chart_category=None, *, message="Tool request unavailable or not permitted."):
    diagnostic = {"phase": phase, "kind": kind}
    if chart_category is not None:
        diagnostic["chart_category"] = chart_category
    return types.CallToolResult(content=[types.TextContent(type="text", text=message)],
                                isError=True,
                                _meta={"memebench_tool_error": diagnostic})


def parameter_hint(violation, schema):
    """Return only installed schema facts; never echo rejected values or unknown keys."""
    props = schema["properties"]
    path = tuple(violation.path)
    if len(path) == 1 and path[0] in props:
        field = path[0]
        rule = props[field]
        if "enum" in rule:
            return f"Invalid {field}. Choose one of: {', '.join(rule['enum'])}."
        if rule.get("type") == "integer":
            upper = f" and <= {rule['maximum']}" if "maximum" in rule else ""
            return f"Invalid {field}. Use an integer >= {rule['minimum']}{upper}."
    if not props:
        return "This tool takes no arguments; supply an empty JSON object {}."
    return f"Supply an object using only these fields: {', '.join(props)}."


def create_server(task, sample, role, *, allow_reply_text=True, run_binding=None, chart_diagnostics=False,
                  record_call=None, artifact_root=None, artifact_audit=None, query_events=None, tool_limiter=None,
                  evidence_projection="full", initial_metadata=None):
    """Bind a trusted issued sample with existing task/role policy, not client input."""
    if evidence_projection not in ARMS:
        raise ValueError("Unknown Q1 arm")
    def capture(*,system,user,tools):
        if system == ROLE_PROMPTS[role].SYSTEM:
            system = MODERN_SYSTEM[role]
        return system,safe_observation(user,initial_metadata=initial_metadata,evidence_projection=evidence_projection),bind_role_tools(role,tools,allow_reply_text=allow_reply_text)
    system,user,tools=task.run_with_tool(capture,sample,role=role)
    specs = {s["name"]:s for s in tools.tool_schemas}
    validators={k:InputValidator(s["input_schema"], format_checker=INPUT_FORMATS) for k,s in specs.items()}
    if artifact_root is not None:
        from .query_artifacts import materialize
        if artifact_audit is None or not artifact_root.is_dir():
            raise ValueError("Query artifact mount not ready")
        for spec in specs.values():
            if spec["name"] in FILE_TOOLS:
                spec["description"] += " History pages are saved as read-only files under /query; the response contains path, rows, columns, count and next_offset. Chart image paths are provided separately."
            else:
                spec["description"] += " Small summaries are returned inline; large pages, if any, are saved as read-only files under /query."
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
    # Bound roles may share the same mutable ParquetFile/reader and cache.
    # Serialize those readers across roles, not just requests within a role.
    if tool_limiter is None:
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
        if record_call is not None:
            record_call(name if name in validators else None)
        if name not in validators:
            return deny("tool_registry", message="Unknown tool. Use a name from the current tool catalog.")
        phase="request_size"
        request_id=None
        started=None
        outcome="cancelled"
        def event(kind,**details):
            if query_events is not None and request_id is not None:
                with query_events.open("a") as stream:
                    stream.write(json.dumps({"request":request_id,"event":kind,"role":role,"tool":name,
                         "at":datetime.now(timezone.utc).isoformat(),**details})+"\n")
        try:
            if len(json.dumps(arguments).encode())>4096:
                return deny(phase, message="Request too large. Pass only the parameters shown in the tool schema.")
            phase="schema"
            violation = next(validators[name].iter_errors(arguments), None)
            if violation is not None:
                if name == "token_candlestick_chart":
                    if violation.validator == "dependentRequired":
                        category = "parameter_dependency"
                    elif tuple(violation.path) == ("window_end",):
                        category = "cutoff"
                    elif tuple(violation.path) in (("window_minutes",), ("interval_seconds",)):
                        category = "parameter_value"
                    else:
                        category = None
                    if category is not None:
                        return deny(phase, chart_category=category, message=CHART_ARGUMENT_HINTS[category])
                return deny(phase, message=parameter_hint(violation, specs[name]["input_schema"]))
            phase="execute"
            request_id=uuid4().hex; started=time.monotonic()
            event("dispatch",arguments={k:v for k,v in arguments.items() if k in ("limit","offset","order","window_minutes","interval_seconds","window_end")})
            async with tool_limiter:
                event("begin_execute")
                page=await anyio.to_thread.run_sync(lambda: tools(name,**arguments))
            phase="output_policy"
            _check_output(page)
            # Apply the evaluator-owned treatment before any page/image is
            # materialized or serialized. Full skips the mask entirely.
            if evidence_projection != "full":
                try:
                    page=mask_page(evidence_projection,name,page,allow_reply_text=allow_reply_text)
                except EvidenceWithheld:
                    outcome="completed"
                    return types.CallToolResult(
                        content=[types.TextContent(type="text",text="Evidence unavailable. Do not infer a value or row count.")],
                        structuredContent=WITHHELD_RECEIPT)
            phase="serialize"
            serial=json.dumps(page,ensure_ascii=False,allow_nan=False,default=str)
            if artifact_root is not None and (name in FILE_TOOLS or len(serial.encode())>MAX_PAGE_BYTES):
                receipt=materialize(artifact_root, artifact_audit, name, arguments, page)
                outcome="completed"
                return types.CallToolResult(content=[types.TextContent(type="text",text=json.dumps(receipt,ensure_ascii=False))],structuredContent=receipt)
            if len(serial.encode())>MAX_PAGE_BYTES:
                return deny("page_size", message="Page too large. Lower limit, then page via next_offset.")
            outcome="completed"
            return types.CallToolResult(content=[types.TextContent(type="text",text="Read-only evidence page in structuredContent.")],
                                        structuredContent=json.loads(serial))
        except Exception as exc:
            outcome="failed"
            # Fixed type categories only: never exception messages, paths or values.
            kind=type(exc).__name__
            if kind not in {"ValueError", "TypeError", "OverflowError", "TimeoutError", "RuntimeError"}:
                kind="other"
            category = chart_error_category(exc) if name == "token_candlestick_chart" else None
            if phase == "execute" and category in CHART_ARGUMENT_HINTS:
                return deny(phase, kind, category, message=CHART_ARGUMENT_HINTS[category])
            return deny(phase, kind, category if chart_diagnostics else None)
        finally:
            if started is not None:event(outcome,phase=phase,elapsed_ms=round((time.monotonic()-started)*1000))

    return server
