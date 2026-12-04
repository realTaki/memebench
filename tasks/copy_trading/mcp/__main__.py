"""Launch the modern role server from a trusted operator process."""
import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys

from mcp.server.stdio import stdio_server
from .server import create_server


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",type=Path,required=True)
    p.add_argument("--role",choices=("coin","wallet","timing"),required=True)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--timing-train-profile",type=Path)
    p.add_argument("--allow-raw-replies",action="store_true")
    p.add_argument("--run-binding",help="Opaque supervisor nonce to correlate the three role connections")
    args=p.parse_args()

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
    sample,=task.sample(1,seed=args.seed,scope="all",min_wallet_prior_tokens=16)
    server=create_server(task,sample,args.role,allow_reply_text=args.allow_raw_replies,run_binding=args.run_binding)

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
