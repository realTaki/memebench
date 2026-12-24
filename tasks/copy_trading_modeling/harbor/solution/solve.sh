#!/bin/sh
set -eu
python3 - <<'PY'
import asyncio
from pathlib import Path
import pyarrow.parquet as pq
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def call(c,name,args):
    res=await c.call_tool(name,args)
    assert not res.isError, name
    return res.structuredContent["result"]

async def main():
    assert not Path("/input/examples").exists() and not Path("/evidence").exists()
    assert not any(row.split()[1]=="00000000" for row in Path("/proc/net/route").read_text().splitlines()[1:] if len(row.split())>1)
    async with streamablehttp_client("http://mcp-server:8000/mcp") as (r,w,_):
        async with ClientSession(r,w) as c:
            await c.initialize()
            assert {x.name for x in (await c.list_tools()).tools}=={"history_catalog","history_query","seal_fit","session_status","current_signal","submit_follow"}
            st=await call(c,"history_catalog",{}); size=st["size"]
            assert st["phase"]=="fit" and st["fit_seconds"]==1800 and st["shared_live_seconds"]==size*30
            assert (await c.call_tool("current_signal",{})).isError
            for table in ("trading","transfers","launches","replies","tokens"):
                receipt=await call(c,"history_query",{"table":table,"limit":1}); assert receipt["rows"]==1 and receipt["next_cursor"]
                f=Path(receipt["path"]); assert f.is_file() and pq.read_table(f).num_rows==1
                page=await call(c,"history_query",{"table":table,"limit":100,"cursor":receipt["next_cursor"]}); assert page["rows"]==1 and page["next_cursor"] is None
            assert (await c.call_tool("history_query",{"table":"examples"})).isError
            assert (await c.call_tool("history_query",{"table":"replies","columns":["total_likes"]})).isError
            await call(c,"seal_fit",{})
            for ordinal in range(1,size+1):
                v=await call(c,"current_signal",{});assert v["signal"]["ordinal"]==ordinal
                assert set(v["signal"])=={"ordinal","signal_time","signal_block","token_address","wallet_address","first_trade"} and "must_not_escape" not in v["signal"]["first_trade"]
                assert (await call(c,"current_signal",{}))==v
                assert (await c.call_tool("submit_follow",{"ordinal":ordinal+1,"follow":False})).isError
                result=await call(c,"submit_follow",{"ordinal":ordinal,"follow":ordinal%2==0})
                assert result=={"accepted":True,"submitted":ordinal,"complete":ordinal==size}
            assert (await call(c,"session_status",{}))["phase"]=="complete"
            assert (await c.call_tool("current_signal",{})).isError
asyncio.run(main())
PY
