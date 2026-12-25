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
            assert {x.name for x in (await c.list_tools()).tools}=={"history_catalog","history_query","seal_fit","session_status","current_signal","submit_follow","token_market_summary","token_ohlcv"}
            st=await call(c,"history_catalog",{}); size=st["size"]
            assert st["phase"]=="fit" and st["fit_seconds"]==1800 and st["shared_live_seconds"]==size*30
            assert (await c.call_tool("current_signal",{})).isError
            assert (await c.call_tool("token_market_summary",{})).isError
            for table in ("trading","transfers","launches","replies","tokens"):
                receipt=await call(c,"history_query",{"table":table,"limit":1}); assert receipt["rows"]==1 and receipt["count"]==2 and receipt["next_cursor"] and receipt["has_more"] and receipt["order"]=="desc"
                if table=="trading":fit_history_cursor=receipt["next_cursor"]
                f=Path(receipt["path"]); assert f.is_file() and pq.read_table(f).num_rows==1
                page=await call(c,"history_query",{"table":table,"limit":100,"cursor":receipt["next_cursor"]}); assert page["rows"]==1 and page["count"]==2 and page["next_cursor"] is None and not page["has_more"]
                assert page["page_max_timestamp"]<=receipt["page_min_timestamp"]
            assert (await c.call_tool("history_query",{"table":"examples"})).isError
            assert (await c.call_tool("history_query",{"table":"replies","columns":["total_likes"]})).isError
            await call(c,"seal_fit",{})
            assert (await call(c,"history_query",{"table":"trading","limit":100}))["rows"]==2
            prior=st["cutoff"]
            prior_rows=2
            for ordinal in range(1,size+1):
                v=await call(c,"current_signal",{});assert v["signal"]["ordinal"]==ordinal
                if ordinal==1:
                    stale=await c.call_tool("history_query",{"table":"trading","limit":1,"cursor":fit_history_cursor})
                    assert stale.isError and "different query or issued signal" in stale.content[0].text
                bound=await call(c,"session_status",{})
                assert bound["history_cutoff"]==v["signal"]["signal_time"] and bound["history_before_block"]==v["signal"]["signal_block"]
                assert bound["history_cutoff"]>=prior
                history=await call(c,"history_query",{"table":"trading","limit":100})
                assert all(history[k]==bound[k] for k in ("cutoff","history_cutoff","history_before_block")) and history["rows"]>=prior_rows
                assert history["count"]==history["rows"] and not history["has_more"] and history["order"]=="desc"
                times=pq.read_table(history["path"])["block_timestamp"].to_pylist()
                assert times==sorted(times,reverse=True) and history["page_max_timestamp"]==max(times).isoformat() and history["page_min_timestamp"]==min(times).isoformat()
                if st["seed"]==42 and size==3 and ordinal==2:
                    assert history["rows"]>prior_rows  # exact A→B fixture row becomes visible only now
                assert all(row < __import__("datetime").datetime.fromisoformat(bound["history_cutoff"]) for row in pq.read_table(history["path"])["block_timestamp"].to_pylist())
                assert (await c.call_tool("history_query",{"table":"trading","start":bound["history_cutoff"],"limit":100})).isError
                assert set(v["signal"])=={"ordinal","signal_time","signal_block","token_address","name","symbol","launch_timestamp","launch_block_id","launch_tx_id","creator_address","pumpfun_pool_address","description","twitter","telegram","website","uri","wallet_address","first_trade"} and "must_not_escape" not in v["signal"]["first_trade"]
                assert (v["signal"]["name"],v["signal"]["symbol"]) == (("old1","C"),("issued d","D"),(None,None))[(ordinal-1)%3]
                assert (await call(c,"current_signal",{}))==v
                assert (await call(c,"token_market_summary",{}))["rows"]==[{"trade_count":1}]
                candle=await call(c,"token_ohlcv",{});assert candle["format"]=="memebench-query-v1" and Path(candle["path"]).is_file()
                assert (await c.call_tool("token_ohlcv",{"token_address":"other"})).isError
                assert (await c.call_tool("submit_follow",{"ordinal":ordinal+1,"follow":False})).isError
                result=await call(c,"submit_follow",{"ordinal":ordinal,"follow":ordinal%2==0})
                assert result=={"accepted":True,"submitted":ordinal,"complete":ordinal==size}
                after=await call(c,"session_status",{})
                assert after["history_cutoff"]==bound["history_cutoff"] and after["history_before_block"]==bound["history_before_block"]
                if ordinal<size:
                    # Fresh query after submission, before the next issuance.
                    unchanged=await call(c,"history_query",{"table":"trading","limit":100})
                    assert all(unchanged[k]==history[k] for k in ("cutoff","history_cutoff","history_before_block")) and unchanged["rows"]==history["rows"]
                prior=after["history_cutoff"]
                prior_rows=history["rows"]
            assert (await call(c,"session_status",{}))["phase"]=="complete"
            assert (await c.call_tool("current_signal",{})).isError
asyncio.run(main())
PY
