#!/bin/sh
set -eu
python3 - <<'PY'
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

@asynccontextmanager
async def connect(path):
    async with streamablehttp_client("http://mcp-server:8000"+path) as (r,w,_):
        async with ClientSession(r,w) as c:
            await c.initialize()
            yield c

async def main():
    assert not Path("/input/shared").exists() and not Path("/evidence").exists()
    for role,tool in (("coin","token_comment_bot"),("wallet","wallet_rolling_returns"),("timing","timing_amount_quantity")):
        async with connect("/"+role+"/mcp") as c:
            names = {x.name for x in (await c.list_tools()).tools}
            assert tool in names and "label" not in names
            observation = (await c.read_resource("memebench://case/observation")).contents[0].text
            assert "token_address" in observation and "sample_id" not in observation
            assert not (await c.call_tool(tool,{})).isError
    async with connect("/mcp") as c:
        assert not (await c.call_tool("submit_follow",{"follow":True})).isError
asyncio.run(main())
PY
