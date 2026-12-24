#!/bin/sh
set -eu
python3 - <<'PY'
import asyncio
import json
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
    # The local no-web trial network contains only the trusted sidecar.
    assert not any(line.split()[1]=="00000000" for line in Path("/proc/net/route").read_text().splitlines()[1:])
    async with connect("/mcp") as decision:
        case=(await decision.call_tool("get_case",{})).structuredContent["result"]
        i=case["ordinal"]
        amount=case["observation"]["first_trade"]["amount_usd"]
        assert amount >= 120 and amount % 120 == 0
        assert "sample_id" not in case["observation"] and "outcome" not in case["observation"]
        for role,tool in (("coin","token_comment_bot"),("wallet","wallet_rolling_returns"),("timing","timing_amount_quantity")):
            async with connect("/"+role+"/mcp") as c:
                names = {x.name for x in (await c.list_tools()).tools}
                assert tool in names and "label" not in names
                observation = (await c.read_resource("memebench://case/observation")).contents[0].text
                assert "token_address" in observation and "sample_id" not in observation
                obs=json.loads(json.loads(observation)["user"].rsplit("\nObservation: ",1)[1])
                assert obs["first_trade"]["amount_usd"]==amount
                assert not (await c.call_tool(tool,{})).isError
        if i == 3:
            await asyncio.sleep(60)  # native Harbor test-only 8-second timeout
        else:
            assert not (await decision.call_tool("submit_follow",{"follow":i==1})).isError
            assert (await decision.call_tool("submit_follow",{"follow":i!=1})).isError
asyncio.run(main())
PY
