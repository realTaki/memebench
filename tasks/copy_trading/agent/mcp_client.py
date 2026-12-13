"""Owner-configured MCP connections. No data mounts, selectors, scores or model keys."""
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit

from .auth import Stop
from .contract import EvidenceTimeout, ROLE_TOOLS

RESOURCE = "memebench://case/observation"
ROLES = ("coin", "wallet", "timing")


def _unique(items):
    result = dict(items)
    if len(items) != len(result):
        raise Stop("Duplicate key in MCP input")
    return result


def endpoint(spec):
    """Return a validated operator-provisioned transport; never accept model-selected routes."""
    if not isinstance(spec, dict):
        raise Stop("Invalid MCP endpoint")
    mode = spec.get("transport")
    if mode == "stdio":
        if (set(spec) != {"transport","command","args"} or not isinstance(spec["command"],str)
            or not Path(spec["command"]).is_absolute() or "\x00" in spec["command"]
            or not isinstance(spec["args"], list) or len(spec["args"]) > 32
            or any(not isinstance(a,str) or len(a)>2048 or "\x00" in a for a in spec["args"])):
            raise Stop("Use an absolute operator-owned bridge executable and fixed argument list")
    elif mode == "streamable-http":
        if set(spec) != {"transport","url"} or not isinstance(spec["url"],str):
            raise Stop("Invalid private MCP URL")
        u = urlsplit(spec["url"])
        try:
            loopback = ipaddress.ip_address(u.hostname).is_loopback
        except (ValueError, TypeError):
            loopback = False
        if (not loopback or u.scheme not in ("http","https") or not u.port
            or u.username is not None or u.password is not None or u.query or u.fragment
            or u.path != "/mcp" or any(c.isspace() for c in spec["url"])):
            raise Stop("Use a literal loopback IP:port/mcp via a private tunnel")
    else:
        raise Stop("Unsupported MCP transport")
    return spec


def config(path, selected):
    flags = os.O_RDONLY | getattr(os,"O_NOFOLLOW",0) | getattr(os,"O_NONBLOCK",0)
    with os.fdopen(os.open(path,flags),"rb") as f:
        mode = os.fstat(f.fileno()).st_mode
        if not stat.S_ISREG(mode) or mode & 0o022:
            raise Stop("MCP config must be a regular file not writable by group or others")
        raw = f.read(32769)
    if len(raw)>32768:
        raise Stop("Oversized MCP config")
    d = json.loads(raw,object_pairs_hook=_unique)
    if not isinstance(d,dict) or set(d)!={"roles"} or not isinstance(d["roles"],dict):
        raise Stop("MCP config must contain roles only")
    roles = d["roles"]
    if set(roles)-set(ROLES) or not set(selected).issubset(roles):
        raise Stop("Missing or unknown MCP role binding")
    return {r:endpoint(roles[r]) for r in selected}


def tool_failure_diagnostics(exc):
    """Operator-only enum/name metadata; exception text and model replies stay fixed."""
    if isinstance(exc, BaseExceptionGroup):
        return [row for child in exc.exceptions for row in tool_failure_diagnostics(child)]
    raw=getattr(exc,"tool_diagnostic",None)
    if not isinstance(raw,dict): return []
    names={name for tools in ROLE_TOOLS.values() for name in tools}
    phases={"call_budget","tool_registry","request_size","schema","execute",
            "output_policy","serialize","page_size","missing_page","unclassified"}
    kinds={"rejected","ValueError","TypeError","OverflowError","TimeoutError","RuntimeError","other"}
    if not all(type(raw.get(key)) is str for key in ("tool","phase","kind")): return []
    if (raw.get("tool") not in names or raw.get("phase") not in phases
            or raw.get("kind") not in kinds): return []
    diagnostic = {key:raw[key] for key in ("tool","phase","kind")}
    from ..mcp.chart_diagnostics import CATEGORIES
    category = raw.get("chart_category")
    if raw["tool"] == "token_candlestick_chart" and type(category) is str and category in CATEGORIES:
        diagnostic["chart_category"] = category
    return [diagnostic]


class RoleConnection:
    def __init__(self, session, observation, schemas):
        self._session = session
        self.observation = observation
        self.tool_schemas = schemas
        self.names = tuple(s["name"] for s in schemas)

    async def call(self, name, **args):
        if name not in self.names: raise Stop("Unregistered MCP tool for this role")
        from mcp.shared.exceptions import McpError
        try:
            result = await self._session.call_tool(name,args)
        except McpError as e:
            if e.error.code == 408:
                raise EvidenceTimeout from None
            raise
        if result.isError or not isinstance(result.structuredContent,dict):
            exc=Stop("MCP tool failed or returned no structured page")
            meta=getattr(result,"meta",None)
            raw=meta.get("memebench_tool_error") if isinstance(meta,dict) else None
            raw=raw if isinstance(raw,dict) else {}
            exc.tool_diagnostic={"tool":name,"phase":raw.get("phase","unclassified" if result.isError else "missing_page"),
                                 "kind":raw.get("kind","rejected")}
            from ..mcp.chart_diagnostics import CATEGORIES
            category = raw.get("chart_category")
            if name == "token_candlestick_chart" and type(category) is str and category in CATEGORIES:
                exc.tool_diagnostic["chart_category"] = category
            # A caller may serialize Stop text. Keep diagnostics in a separate attribute.
            raise exc
        return result.structuredContent


async def _connect(stack, role, ep, required):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from mcp.client.streamable_http import streamable_http_client
    from pydantic import AnyUrl
    if ep["transport"] == "stdio":
        # The SDK's stdio env allowlist does not forward model/API secrets.
        # A bridge is an explicitly trusted local executable, not a sandbox.
        params = StdioServerParameters(command=ep["command"],args=ep["args"])
        quiet = stack.enter_context(open(os.devnull,"w"))
        read,write = await stack.enter_async_context(stdio_client(params,errlog=quiet))
    else:
        import httpx
        http = await stack.enter_async_context(httpx.AsyncClient(
            timeout=httpx.Timeout(120,connect=10),trust_env=False,follow_redirects=False))
        read,write,_ = await stack.enter_async_context(streamable_http_client(ep["url"],http_client=http))
    # The case owner enforces one deadline across local MCP and model calls.
    # Keep the standalone HTTP transport timeout independent of that policy.
    session = await stack.enter_async_context(ClientSession(read, write))
    await session.initialize()
    listed = await session.list_tools()
    names = [t.name for t in listed.tools]
    if listed.nextCursor or len(names)!=len(required) or set(names)!=set(required):
        raise Stop("MCP registry must match this single role exactly")
    specs=[]
    for t in listed.tools:
        s=t.inputSchema
        # Only pagination, approved sort direction, chart windows and the fixed original bot
        # enum may appear. No database selector, arbitrary path, or time cutoff.
        allowed={"limit","offset"}
        if t.name in ("token_history","wallet_history","token_ohlcv","token_transfers",
                      "token_replies","wallet_closed_projects","wallet_open_positions"):
            allowed.add("order")
        if t.name=="token_candlestick_chart": allowed.update(("window_minutes","interval_seconds","window_end"))
        if t.name=="copytrading_original": allowed.add("bot")
        if (not isinstance(s,dict) or s.get("type")!="object" or s.get("additionalProperties") is not False
            or not isinstance(s.get("properties"),dict) or not set(s["properties"])<=allowed):
            raise Stop("MCP schema exposes unexpected selection parameters")
        if "order" in s["properties"] and s["properties"]["order"].get("enum")!=["asc","desc"]:
            raise Stop("MCP sort order parameter must be a fixed asc/desc enum")
        if "bot" in s["properties"] and s["properties"]["bot"].get("enum")!=[role+"_bot"]:
            raise Stop("MCP original bot is not bound to the configured role")
        specs.append({"name":t.name,"description":t.description or t.name,"input_schema":s})
    res=await session.read_resource(AnyUrl(RESOURCE))
    contents=res.contents
    if (len(contents)!=1 or str(contents[0].uri)!=RESOURCE or not isinstance(getattr(contents[0],"text",None),str)
        or contents[0].mimeType!="application/json" or len(contents[0].text.encode())>64000):
        raise Stop("Invalid MCP case observation representation")
    obs=json.loads(contents[0].text,object_pairs_hook=_unique)
    fields={"role","system","user","allow_reply_text"}
    if (not isinstance(obs,dict) or set(obs) not in (fields, fields|{"run_binding"}) or obs["role"]!=role
        or type(obs["allow_reply_text"]) is not bool
        or any(not isinstance(obs[x],str) or not obs[x].strip() for x in ("system","user"))
        or "run_binding" in obs and
            (not isinstance(obs["run_binding"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}",obs["run_binding"]))):
        raise Stop("Unexpected role or fields in MCP observation")
    return RoleConnection(session,obs,tuple(specs))


def with_roles(path, selected, registry, body, *, allow_reply_text=False):
    """Preflight every selected endpoint before authenticating or inferring."""
    from contextlib import AsyncExitStack
    import anyio
    eps = config(path,selected)
    async def drive():
        async with AsyncExitStack() as stack:
            handles={r:await _connect(stack,r,eps[r],registry[r]) for r in selected}
            if any(h.observation["allow_reply_text"] and not allow_reply_text for h in handles.values()):
                raise Stop("MCP server allows raw replies without client opt-in")
            if len(handles)>1:
                binds={h.observation.get("run_binding") for h in handles.values()}
                if len(binds)!=1 or None in binds:
                    raise Stop("Three-role run needs matching supervisor-issued run bindings")
            try:
                return await body(handles)
            except Stop as exc:
                # Finish MCP cleanup first so task groups do not wrap a safe
                # decision-contract error in an opaque ExceptionGroup.
                stopped = exc
        raise stopped
    return anyio.run(drive)
