"""Launch the modern role server from a trusted operator process."""
import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys

from mcp.server.stdio import stdio_server
from .server import create_server
from ..queue import add_queue_options, task_queue, sealed_batch01_queue


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",type=Path,required=True)
    p.add_argument("--role",choices=("coin","wallet","timing"),required=True)
    add_queue_options(p)
    p.add_argument("--item",type=int,default=1,help="One-based item in this seeded queue")
    p.add_argument("--timing-train-profile",type=Path)
    p.add_argument("--sealed-batch01",type=Path,help=argparse.SUPPRESS)
    p.add_argument("--allow-raw-replies",action="store_true")
    p.add_argument("--run-binding",help="Opaque supervisor nonce to correlate the three role connections")
    p.add_argument("--chart-diagnostics",action="store_true",help="Include safe chart failure categories in trusted MCP metadata")
    args=p.parse_args()
    if not 1 <= args.item <= args.count:
        p.error("--item must be between 1 and --count")

    from .. import CopyTrading
    import pyarrow as pa
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    profile=None
    if args.timing_train_profile:
        with args.timing_train_profile.open("rb") as f:
            data=f.read(16_385)
        if len(data)>16_384:
            raise ValueError("Invalid TRAIN profile")
        profile=json.loads(data)
    task=CopyTrading.from_dataset(args.dataset,timing_train_profile=profile)
    if args.sealed_batch01:
        sample=sealed_batch01_queue(task,args.sealed_batch01,offset=args.item-1,count=args.item)[0]
    else:
        sample=task_queue(task,seed=args.seed,count=args.count,paper_only=args.paper_only)[args.item-1]
    server=create_server(task,sample,args.role,allow_reply_text=args.allow_raw_replies,run_binding=args.run_binding,chart_diagnostics=args.chart_diagnostics)

    async def serve():
        async with stdio_server() as (read,write):
            await server.run(read,write,server.create_initialization_options())

    asyncio.run(serve())


if __name__=="__main__":
    logging.getLogger("mcp").setLevel(logging.CRITICAL)
    try:
        main()
    except Exception:
        sys.exit("Modern one-role MCP service stopped; inspect trusted configuration.")
