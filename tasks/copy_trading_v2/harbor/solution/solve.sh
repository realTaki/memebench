#!/bin/sh
set -eu
python3 - <<'PY'
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

@asynccontextmanager
async def connect():
    async with streamablehttp_client("http://mcp-server:8000/mcp") as (r,w,_):
        async with ClientSession(r,w) as c:
            await c.initialize()
            yield c

async def call(c,name,args):
    res = await c.call_tool(name,args)
    assert not res.isError, name
    return res.structuredContent["result"]

async def main():
    assert not Path("/input/examples").exists() and not Path("/evidence").exists()
    async with connect() as c:
        assert {x.name for x in (await c.list_tools()).tools} == {"fit_history","seal_fit"}
        history=await call(c,"fit_history",{"offset":0})
        state={"fit_rows":len(history["rows"])}
        await call(c,"seal_fit",{"state":state})
        assert (await c.call_tool("current_signal",{})).isError
    for ordinal in range(1,201):
        async with connect() as c:
            v=await call(c,"current_signal",{})
            assert set(v["signal"])=={"ordinal","signal_time","signal_block","token_address","wallet_address"}
            assert v["signal"]["ordinal"]==ordinal and v["state"]==state
            await call(c,"submit_follow",{"ordinal":ordinal,"follow":ordinal%2==0})
asyncio.run(main())
PY
