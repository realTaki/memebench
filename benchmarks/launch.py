"""Run a trusted one-case adapter on the public Copy Trading queue."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm_dir", type=Path, help=argparse.SUPPRESS)
    p.add_argument("--dataset", type=Path, default=Path("."))
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--offset", type=int, default=0, help="Items already processed in this queue")
    p.add_argument("--paper-only", action="store_true")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--preview", action="store_true", help="Print sample IDs without calling an agent")
    group.add_argument("--adapter", type=Path, help="Installed one-case agent executable")
    args = p.parse_args()
    if not 0 <= args.offset <= args.count or not 1 <= args.count <= 10000:
        p.error("require 1 <= count <= 10000 and 0 <= offset <= count")
    if args.adapter:
        adapter = args.adapter.resolve()
        if not (adapter.is_file() and os.access(adapter, os.X_OK)):
            p.error("--adapter must name an executable")
    from tasks.copy_trading import CopyTrading
    from tasks.copy_trading.queue import task_queue
    dataset = args.dataset.resolve()
    task = CopyTrading.from_dataset(dataset)
    rows = task_queue(task, seed=args.seed, count=args.count, offset=args.offset, paper_only=args.paper_only)
    arm = json.loads((args.arm_dir / "result.json").read_text())
    for item, row in enumerate(rows, start=args.offset + 1):
        out = {"item": item, "sample_id": row["sample_id"]}
        if not args.preview:
            with tempfile.TemporaryDirectory(prefix="memebench-case-") as tmp:
                config = Path(tmp) / "mcp.json"
                common = ["-m", "tasks.copy_trading.mcp", "--dataset", str(dataset), "--seed", str(args.seed),
                          "--count", str(args.count), "--item", str(item), "--run-binding", secrets.token_hex(16)]
                if args.paper_only:
                    common.append("--paper-only")
                roles = {r: {"transport": "stdio", "command": sys.executable, "args": common + ["--role", r]}
                         for r in ("coin", "wallet", "timing")}
                config.write_text(json.dumps({"roles": roles})); config.chmod(0o600)
                job = {"model": arm["model"], "effort": arm["reasoning_effort"], "harness": arm["harness"],
                       "mcp_config": str(config)}
                proc = subprocess.run([str(adapter)], cwd=ROOT, input=json.dumps(job), text=True,
                                      stdout=subprocess.PIPE, check=True)
                decision = json.loads(proc.stdout)
                if not isinstance(decision, dict) or type(decision.get("follow")) is not bool:
                    raise ValueError(f"expected a Boolean follow decision for item {item}")
                out["follow"] = decision["follow"]
        print(json.dumps(out, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
