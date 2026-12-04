"""Launch an original MCP role with a trusted reviewed fixture."""
import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys

from mcp.server.stdio import stdio_server
from .server import create_reviewed_server


def _load(path):
    with path.open("rb") as f:
        data=f.read(4_000_001)
    if len(data)>4_000_000:
        raise ValueError("Invalid trusted fixture/manifest")
    return json.loads(data)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--role",choices=("coin","wallet","timing"),required=True)
    p.add_argument("--fixture",type=Path,required=True)
    p.add_argument("--reviewed-manifest",type=Path,required=True)
    p.add_argument("--paper-split",choices=("train","validation","test"),default="test")
    p.add_argument("--allow-raw-comments",action="store_true")
    p.add_argument("--run-binding",help="Opaque supervisor nonce to correlate the three role connections")
    args=p.parse_args()
    server=create_reviewed_server(_load(args.fixture),_load(args.reviewed_manifest),args.role,
                                  paper_split=args.paper_split,allow_reply_text=args.allow_raw_comments,
                                  run_binding=args.run_binding)

    async def serve():
        async with stdio_server() as (read,write):
            await server.run(read,write,server.create_initialization_options())

    asyncio.run(serve())


if __name__=="__main__":
    logging.getLogger("mcp").setLevel(logging.CRITICAL)
    try:
        main()
    except Exception:
        sys.exit("Original one-role MCP service stopped; inspect trusted configuration.")
