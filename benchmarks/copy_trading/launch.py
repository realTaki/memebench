"""Run a trusted one-case adapter on the public Copy Trading queue."""
import argparse
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def run_case(adapter, job, timeout):
    """Return one case status; a timeout is an economic skip, not a model vote."""
    with subprocess.Popen([str(adapter)], cwd=ROOT, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, start_new_session=True) as proc:
        try:
            stdout, _ = proc.communicate(json.dumps(job), timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.communicate()
            if isinstance(exc, KeyboardInterrupt):
                raise
            return {"status": "timeout", "follow": False}
    if proc.returncode != 0:
        return {"status": "error", "follow": None, "exit_code": proc.returncode}
    try:
        decision = json.loads(stdout)
    except (json.JSONDecodeError, ValueError):
        return {"status": "error", "follow": None}
    if not isinstance(decision, dict) or (decision.get("status") not in ("timeout", "error") and type(decision.get("follow")) is not bool):
        return {"status": "error", "follow": None}
    timed_out = decision.get("status") == "timeout"
    result = {"status": "timeout", "follow": False} if timed_out else {"status": "answered", "follow": decision["follow"]}
    if decision.get("status") == "error":
        result = {"status": "error", "follow": None}
    usage = decision.get("usage")
    if isinstance(usage, dict):
        allowed = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens", "total_tokens", "requests", "metered_requests")
        result["usage"] = {k: usage[k] for k in allowed if type(usage.get(k)) is int and usage[k] >= 0}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm_dir", type=Path, help=argparse.SUPPRESS)
    p.add_argument("--dataset", type=Path, default=Path("."))
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--offset", type=int, default=0, help="Items already processed in this queue")
    p.add_argument("--paper-only", action="store_true")
    p.add_argument("--sealed-batch01",type=Path,help="Use a trusted local copy of the exact historical Batch01 roster")
    p.add_argument("--case-timeout", type=int, default=600, help="Seconds allowed for one item (default: 600)")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--preview", action="store_true", help="Print sample IDs without calling an agent")
    group.add_argument("--adapter", type=Path, help="Installed one-case agent executable")
    args = p.parse_args()
    if args.case_timeout <= 0:
        p.error("--case-timeout must be positive")
    if not 0 <= args.offset <= args.count or not 1 <= args.count <= 10000:
        p.error("require 1 <= count <= 10000 and 0 <= offset <= count")
    if args.adapter:
        adapter = args.adapter.resolve()
        if not (adapter.is_file() and os.access(adapter, os.X_OK)):
            p.error("--adapter must name an executable")
    from tasks.copy_trading import CopyTrading
    from tasks.copy_trading.queue import task_queue, sealed_batch01_queue
    dataset = args.dataset.resolve()
    task = CopyTrading.from_dataset(dataset)
    if args.sealed_batch01:
        if args.seed!=42 or not args.paper_only:
            p.error("the sealed Batch01 roster requires --seed 42 --paper-only")
        rows=sealed_batch01_queue(task,args.sealed_batch01,offset=args.offset,count=args.count)
    else:
        rows=task_queue(task,seed=args.seed,count=args.count,offset=args.offset,paper_only=args.paper_only)
    arm = json.loads((args.arm_dir / "result.json").read_text())
    errors = 0
    for item, row in enumerate(rows, start=args.offset + 1):
        out = {"item": item, "sample_id": row["sample_id"]}
        if not args.preview:
            with tempfile.TemporaryDirectory(prefix="memebench-case-") as tmp:
                config = Path(tmp) / "mcp.json"
                common = ["-m", "tasks.copy_trading.mcp", "--dataset", str(dataset), "--seed", str(args.seed),
                          "--count", str(args.count), "--item", str(item), "--run-binding", secrets.token_hex(16)]
                if args.paper_only:
                    common.append("--paper-only")
                if args.sealed_batch01:
                    common.extend(["--sealed-batch01",str(args.sealed_batch01.resolve())])
                roles = {r: {"transport": "stdio", "command": sys.executable, "args": common + ["--role", r]}
                         for r in ("coin", "wallet", "timing")}
                config.write_text(json.dumps({"roles": roles})); config.chmod(0o600)
                job = {"model": arm["model"], "effort": arm["reasoning_effort"], "harness": arm["harness"],
                       "mcp_config": str(config), "case_timeout_seconds": args.case_timeout}
                out.update(run_case(adapter, job, args.case_timeout))
                errors = errors + 1 if out["status"] == "error" else 0
        print(json.dumps(out, separators=(",", ":")), flush=True)
        if errors >= 3:
            sys.exit("Stopped after three consecutive adapter errors; inspect local logs before resuming.")


if __name__ == "__main__":
    main()
