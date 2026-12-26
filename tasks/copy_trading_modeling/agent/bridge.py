"""One persistent modeling MCP client for JS harnesses; no scoring or dataset access."""
import asyncio
import json
import sys

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "http://mcp-server:8000/mcp"


# Error text and request arguments may contain private data. Keep only
# bounded exception classes and the exact pipeline stage.
ERROR_KINDS = frozenset({
    "ReadError", "WriteError", "ConnectError", "CloseError", "RemoteProtocolError",
    "LocalProtocolError", "ReadTimeout", "WriteTimeout", "ConnectTimeout", "PoolTimeout",
    "HTTPStatusError", "HTTPError", "McpError", "MCPError", "EndOfStream",
    "BrokenResourceError", "ClosedResourceError", "BrokenPipeError", "ConnectionResetError",
    "ConnectionError", "TimeoutError", "JSONDecodeError", "ValidationError",
    "TypeError", "ValueError", "KeyError", "RuntimeError", "OSError", "ExceptionGroup",
})


def bridge_fault(stage, error):
    kinds, pending = [], [error]
    visited = 0
    while pending and visited < 32 and len(kinds) < 8:
        exc = pending.pop()
        visited += 1
        if isinstance(exc, BaseExceptionGroup):
            pending.extend(reversed(exc.exceptions[:max(0, 32-visited-len(pending))]))
            continue
        name = type(exc).__name__
        kinds.append(name if name in ERROR_KINDS else "other")
    return {"stage": stage, "exception_kinds": kinds or ["other"]}


def emit(value):
    print(json.dumps(value, ensure_ascii=False, allow_nan=False), flush=True)


async def main():
    stage = "connect"
    request_id = None
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(None,connect=10),trust_env=False,follow_redirects=False) as http, streamable_http_client(URL,http_client=http) as (read, write, _):
            async with ClientSession(read, write) as session:
                stage = "initialize"
                await session.initialize()
                stage = "list_tools"
                inventory = await session.list_tools()
                emit({"tools": [{"name": tool.name, "description": tool.description or "",
                                 "inputSchema": tool.inputSchema} for tool in inventory.tools]})
                while True:
                    stage = "read_request"
                    line = await asyncio.to_thread(sys.stdin.readline)
                    if not line:
                        break
                    stage = "decode_request"
                    request = json.loads(line)
                    request_id = request["id"]
                    try:
                        stage = "call_tool"
                        result = await session.call_tool(request["name"], request["arguments"])
                        stage = "serialize_result"
                        emit({"id": request_id, "result": result.model_dump(mode="json", by_alias=True)})
                        request_id = None
                    except Exception as error:
                        # Still fail this request and exit, but return its safe
                        # actual transport/serialization stage and type.
                        emit({"id": request_id, "transport_error": "mcp_call_failed",
                              "fault": bridge_fault(stage, error)})
                        request_id = None
                        stage = "close"
                        return
                stage = "close"
    except Exception as error:
        fault = bridge_fault(stage, error)
        print(json.dumps({"event": "modeling_bridge_error", "fault": fault}),
              file=sys.stderr, flush=True)
        # Native MCP's HTTP task group can cancel call_tool and raise its
        # transport exception only on context exit. Deliver that same safe
        # fault to the pending JS request before EOF; never expose raw errors.
        if stage == "call_tool" and request_id is not None:
            emit({"id": request_id, "transport_error": "mcp_call_failed", "fault": fault})
        raise


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        sys.exit(1)
