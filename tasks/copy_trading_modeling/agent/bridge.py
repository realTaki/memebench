"""One persistent modeling MCP client for JS harnesses; no scoring or dataset access."""
import asyncio
import json
import sys

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "http://mcp-server:8000/mcp"


def emit(value):
    print(json.dumps(value, ensure_ascii=False, allow_nan=False), flush=True)


async def main():
    async with httpx.AsyncClient(timeout=httpx.Timeout(None,connect=10),trust_env=False,follow_redirects=False) as http, streamable_http_client(URL,http_client=http) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            inventory = await session.list_tools()
            emit({"tools": [{"name": tool.name, "description": tool.description or "",
                             "inputSchema": tool.inputSchema} for tool in inventory.tools]})
            while line := await asyncio.to_thread(sys.stdin.readline):
                request = json.loads(line)
                try:
                    result = await session.call_tool(request["name"], request["arguments"])
                    emit({"id": request["id"], "result": result.model_dump(mode="json", by_alias=True)})
                except Exception:
                    # No payload, connection secret or provider exception text in diagnostics.
                    emit({"id": request["id"], "transport_error": "mcp_call_failed"})
                    return


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        print("MCP transport closed", file=sys.stderr, flush=True)
        sys.exit(1)
