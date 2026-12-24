"""Launch the modern role server from a trusted operator process."""
import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
import sys

from mcp.server.stdio import stdio_server
from .server import create_server
from ..inputs import MountError, input_path
from ..queue import add_queue_options, task_queue, sealed_batch01_queue


def _arrow_threads():
    raw = os.environ.get("MEMEBENCH_ARROW_THREADS")
    if raw is not None:
        val = int(raw)
        if 1 <= val <= 32:
            return val
    return min(4, max(1, os.cpu_count() or 1))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--task-dataset", type=Path, help="Separate read-only task dataset containing examples.parquet")
    p.add_argument("--role", choices=("coin", "wallet", "timing"), required=True)
    add_queue_options(p)
    p.add_argument("--item", type=int, default=1, help="One-based item in this seeded queue")
    p.add_argument("--row-group", type=int, help=argparse.SUPPRESS)
    p.add_argument("--row-offset", type=int, help=argparse.SUPPRESS)
    p.add_argument("--sample-id", help=argparse.SUPPRESS)
    p.add_argument("--timing-train-profile", type=Path)
    p.add_argument("--sealed-batch01", type=Path, help=argparse.SUPPRESS)
    p.add_argument("--allow-raw-replies", dest="allow_raw_replies", action="store_true", default=True,
                   help="Include raw reply text in token_replies (default: enabled)")
    p.add_argument("--withhold-raw-replies", dest="allow_raw_replies", action="store_false",
                   help="Withhold raw reply text in token_replies")
    p.add_argument("--run-binding", help="Opaque supervisor nonce to correlate the three role connections")
    p.add_argument("--chart-diagnostics", action="store_true", help="Include safe chart failure categories in trusted MCP metadata")
    p.add_argument("--call-meter", type=Path, help=argparse.SUPPRESS)
    args = p.parse_args()
    direct_coords = (args.row_group, args.row_offset, args.sample_id)
    if any(x is not None for x in direct_coords):
        if any(x is None for x in direct_coords):
            p.error("--row-group, --row-offset, and --sample-id must be supplied together")
    elif not 1 <= args.item <= args.count:
        p.error("--item must be between 1 and --count")

    from .. import CopyTrading
    import pyarrow as pa
    threads = _arrow_threads()
    pa.set_cpu_count(threads)
    pa.set_io_thread_count(threads)
    profile = None
    if args.timing_train_profile:
        with input_path(args.timing_train_profile).open("rb") as f:
            data = f.read(16_385)
        if len(data) > 16_384:
            raise ValueError("Invalid TRAIN profile")
        profile = json.loads(data)
    task = CopyTrading.from_dataset(args.dataset, task_dataset=args.task_dataset, timing_train_profile=profile)
    if args.sample_id is not None:
        sample = task.evaluation.issue_direct(args.row_group, args.row_offset, args.sample_id)
    elif args.sealed_batch01:
        sample = sealed_batch01_queue(task, args.sealed_batch01, offset=args.item - 1, count=args.item)[0]
    else:
        sample = task_queue(task, seed=args.seed, count=args.count, paper_only=args.paper_only)[args.item - 1]
    record_call = None
    if args.call_meter and args.run_binding:
        from .meter import recorder
        record_call = recorder(args.call_meter, args.run_binding, args.role)
    server = create_server(task, sample, args.role, allow_reply_text=args.allow_raw_replies,
                           record_call=record_call,
                           run_binding=args.run_binding, chart_diagnostics=args.chart_diagnostics)

    async def serve():
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())

    asyncio.run(serve())


if __name__ == "__main__":
    logging.getLogger("mcp").setLevel(logging.CRITICAL)
    try:
        main()
    except MountError as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit("Modern one-role MCP service stopped; inspect trusted configuration.")
