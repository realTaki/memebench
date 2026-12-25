"""Replay trusted recorded query schedules through the actual Docker MCP, without a model.

Use the same read-only release and roster, supplying each ordinal and its
query-events JSONL. Only safe request arguments and counts are reported.
"""
import argparse
import collections
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from uuid import uuid4
from .job_session import start_mcp

CLIENT = """
import asyncio,json,sys
from contextlib import AsyncExitStack
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
import httpx
async def main():
    async with AsyncExitStack() as stack:
        clients={}
        for role in ('coin','wallet','timing'):
            http=await stack.enter_async_context(httpx.AsyncClient(timeout=httpx.Timeout(None,connect=10)))
            r,w,_=await stack.enter_async_context(streamable_http_client('http://mcp-server:8000/'+role+'/mcp',http_client=http))
            s=await stack.enter_async_context(ClientSession(r,w))
            await s.initialize()
            clients[role]=s
        async def call(row):
            await asyncio.sleep(row[3])
            result=await clients[row[0]].call_tool(row[1],row[2])
            print(json.dumps({'error':bool(result.isError)}),flush=True)
        await asyncio.gather(*(call(row) for row in json.loads(sys.argv[1])))
asyncio.run(main())
"""


def schedule(path):
    rows=[json.loads(l) for l in Path(path).read_text().splitlines()]
    rows=[r for r in rows if r["event"]=="dispatch"]
    start=datetime.fromisoformat(rows[0]["at"])
    # Retain concurrency and subsecond ordering; skip recorded model think time.
    return [[r["role"],r["tool"],r["arguments"],
             round(min(3,(datetime.fromisoformat(r["at"])-start).total_seconds()),3)] for r in rows]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--shared",required=True,type=Path)
    p.add_argument("--examples",required=True,type=Path)
    p.add_argument("--roster",required=True,type=Path)
    p.add_argument("--case",nargs=2,action="append",required=True,metavar=("ORDINAL","QUERY_EVENTS"))
    p.add_argument("--rounds",type=int,default=3)
    a=p.parse_args()
    roster_raw=a.roster.read_bytes()
    roster=json.loads(roster_raw)
    failed=False
    with tempfile.TemporaryDirectory(prefix="memebench-query-concurrency-") as tmp:
        t=Path(tmp)
        (t/"roster").mkdir()
        (t/"roster/roster.json").write_bytes(roster_raw)
        env=dict(MEME_INPUT_MODE="local-release",MEME_ROSTER_SHA256=hashlib.sha256(roster_raw).hexdigest(),
                 MEME_SEED=str(roster["seed"]),MEME_SIZE=str(roster["size"]),
                 MEME_UID=str(os.getuid()),MEME_GID=str(os.getgid()),MEME_SHARED=str(a.shared.resolve()),
                 MEME_EXAMPLES=str(a.examples.resolve()),MEME_ROSTER=str(t/"roster"),
                 MEME_JOB_EVIDENCE=str(t/"evidence"),MEME_QUERY_ARTIFACTS="1",MEME_QUERY_ROOT=str(t/"queries"))
        name="copy_trading_zeroshot-"+uuid4().hex[:12]
        with start_mcp(env,name,real=False):
            c=env["MEME_MCP_CONTAINER"]
            for ordinal,path in a.case*a.rounds:
                trial=f"case-{int(ordinal):03d}__probe{uuid4().hex[:8]}"
                subprocess.run(["docker","exec",c,"python","tasks/_harbor/serve.py","activate",ordinal,trial],check=True)
                q=schedule(path)
                c2=name+"-probe-agent"
                cmd=["docker","run","--rm","--name",c2,"-i","--network",env["MEME_EVIDENCE_NETWORK"],
                     "--cpus","1","--memory","6g","--memory-swap","6g","memebench-agent:simple","python3","-",json.dumps(q)]
                start=time.monotonic()
                try:
                    result=subprocess.run(cmd,input=CLIENT,text=True,capture_output=True,timeout=35)
                    replies=[json.loads(line) for line in result.stdout.splitlines()]
                    ok=result.returncode==0 and len(replies)==len(q) and not any(r["error"] for r in replies)
                except subprocess.TimeoutExpired:
                    subprocess.run(["docker","rm","-f",c2],capture_output=True)
                    replies=[];ok=False
                events=[json.loads(l) for l in (t/"evidence/query-events.jsonl").read_text().splitlines()]
                counts=collections.Counter(r["event"] for r in events)
                ended={r["request"] for r in events if r["event"] in ("completed","failed","cancelled")}
                pending=[r for r in events if r["event"]=="dispatch" and r["request"] not in ended]
                active=set();peak=0
                for r in events:
                    if r["event"]=="begin_execute":active.add(r["request"]);peak=max(peak,len(active))
                    elif r["event"] in ("completed","failed","cancelled"):active.discard(r["request"])
                ok=ok and counts["dispatch"]==counts["begin_execute"]==counts["completed"]==len(q) and peak==1
                print(json.dumps({"item":int(ordinal),"ok":ok,"responses":len(replies),"dispatched":counts["dispatch"],
                     "completed":counts["completed"],"pending":len(pending),"peak_reader_concurrency":peak,
                     "seconds":round(time.monotonic()-start,2)}),flush=True)
                if not ok:failed=True;break
                subprocess.run(["docker","exec",c,"python","tasks/_harbor/serve.py","collect",trial],check=True)
    if failed:raise SystemExit("MCP query concurrency regression failed")


if __name__=="__main__":main()
