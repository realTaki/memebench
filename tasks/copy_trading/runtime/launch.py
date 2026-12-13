"""Run a trusted one-case adapter on the public Copy Trading queue."""
import argparse
from itertools import islice
import json
import os
from pathlib import Path
import secrets
import signal
import stat
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def _terminal_usage_valid(usage):
    """Require complete metering for the actual number of SDK turns, including the parent."""
    required = {"requests", "metered_requests", "input_tokens", "cached_input_tokens",
                "output_tokens", "total_tokens", "max_input_tokens_per_metered_unit"}
    optional = {"cache_write_tokens", "reasoning_tokens"}
    if not isinstance(usage, dict) or not required <= usage.keys() or usage.keys() - required - optional:
        return False
    if any(type(v) is not int or not 0 <= v <= 9_007_199_254_740_991 for v in usage.values()):
        return False
    if usage["requests"] < 1 or usage["metered_requests"] != usage["requests"]:
        return False
    inputs, cached, outputs = usage["input_tokens"], usage["cached_input_tokens"], usage["output_tokens"]
    maximum = usage["max_input_tokens_per_metered_unit"]
    return (cached <= inputs and usage["total_tokens"] == inputs + outputs
            and maximum <= inputs <= usage["requests"] * maximum
            and usage.get("cache_write_tokens", 0) <= inputs - cached
            and usage.get("reasoning_tokens", 0) <= outputs)


def _completed_decision(receipt, attempt, started, deadline, job):
    """Accept only this owner's complete, pre-deadline terminal record."""
    try:
        fd = os.open(receipt, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd) as handle:
            meta = os.fstat(handle.fileno())
            if not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.getuid() or meta.st_mode & 0o077 or meta.st_size > 1_000_000:
                return None
            def unique_object(pairs):
                out = {}
                for key, value in pairs:
                    if key in out:
                        raise ValueError("duplicate completion key")
                    out[key] = value
                return out
            row = json.load(handle, object_pairs_hook=unique_object)
        if set(row) != {"version", "attempt", "deadline_ns", "completed_ns", "source", "decision"}:
            return None
        if type(row["version"]) is not int or row["version"] != 1 or row["attempt"] != attempt or row["deadline_ns"] != str(deadline) or row["source"] != "sdk_turn_completed":
            return None
        if not isinstance(row["completed_ns"], str) or not row["completed_ns"].isdigit() or len(row["completed_ns"]) > 24:
            return None
        completed = int(row["completed_ns"])
        if not started <= completed < deadline or completed > time.monotonic_ns():
            return None
        decision = row["decision"]
        if not isinstance(decision, dict) or type(decision.get("follow")) is not bool or set(decision) - {"follow", "usage", "auth", "auth_mode"}:
            return None
        if not _terminal_usage_valid(decision.get("usage")):
            return None
        result = adapter_result(json.dumps(decision, allow_nan=False), 0, job)
        return result if result.get("status") == "answered" else None
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return None


def run_case(adapter, job, timeout, *, case_tmp=None):
    """Time decisions by a completed event, retaining owner-bounded process cleanup."""
    env = {**os.environ, "TMPDIR": str(case_tmp)} if case_tmp is not None else None
    started = time.monotonic_ns()
    deadline = started + int(timeout * 1_000_000_000)
    receipt = attempt = None
    outgoing = job
    if case_tmp is not None and adapter == ROOT / "benchmarks/copy_trading/codex-sdk+GPT-6-Luna-Medium/agent/run.mjs":
        receipt = Path(case_tmp) / ("codex-completion-" + secrets.token_hex(16) + ".json")
        attempt = secrets.token_hex(32)
        outgoing = {**job, "_owner_completion": {"path": str(receipt), "attempt": attempt, "deadline_ns": str(deadline)}}
    expired = False
    with subprocess.Popen([str(adapter)], cwd=ROOT, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, env=env,
                          start_new_session=True) as proc:
        try:
            stdout, _ = proc.communicate(json.dumps(outgoing), timeout=max(0, (deadline - time.monotonic_ns()) / 1_000_000_000))
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.communicate()
            if isinstance(exc, KeyboardInterrupt):
                raise
            expired, stdout = True, ""
    elapsed = (time.monotonic_ns() - started) / 1_000_000_000
    completed = _completed_decision(receipt, attempt, started, deadline, job) if receipt else None
    if completed is not None:
        if expired or proc.returncode:
            print("Codex completed turn preserved: cleanup=" + ("owner_deadline_kill" if expired else "post_completion_nonzero"), file=sys.stderr)
        return {**completed, "elapsed_seconds": elapsed}
    if expired:
        return {"status": "timeout", "follow": False, "elapsed_seconds": elapsed}
    result = adapter_result(stdout, proc.returncode, job)
    if receipt and result.get("status") == "answered":
        result = {"status": "error", "follow": None, "reason": "missing_or_invalid_completion_receipt"}
    return {**result, "elapsed_seconds": elapsed}


def copy_usage(result, decision):
    allowed = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens",
               "total_tokens", "requests", "metered_requests", "cache_write_tokens",
               "cache_write_30m_tokens", "cache_write_12h_tokens", "max_input_tokens_per_metered_unit")
    usage = decision.get("usage")
    if isinstance(usage, dict):
        clean = {k: usage[k] for k in allowed if type(usage.get(k)) is int and usage[k] >= 0}
        if clean:
            result["usage"] = clean


def adapter_result(stdout, exit_code, job):
    error = {"status": "error", "follow": None}
    if exit_code != 0:
        error["exit_code"] = exit_code
    try:
        decision = json.loads(stdout)
    except (ValueError, RecursionError):
        return error
    if not isinstance(decision, dict):
        return error
    if exit_code != 0:
        # Pi can return partial usage alongside an explicit failure. Never
        # accept a vote or an apparent successful result on a failed exit.
        if decision.get("status") == "error" and "follow" in decision and decision["follow"] is None:
            copy_usage(error, decision)
        return error
    # Statusless legacy adapters, Pi's "decided", and explicit "answered"
    # may vote. An incomplete/unknown status must never be scored as a vote.
    status = decision.get("status", "answered")
    if status not in ("answered", "decided", "timeout", "error"):
        return {"status": "error", "follow": None, "reason": "adapter_status_unrecognized"}
    if status in ("answered", "decided") and type(decision.get("follow")) is not bool:
        return {"status": "error", "follow": None}
    if status == "timeout" and decision.get("follow") is True:
        return {"status": "error", "follow": None, "reason": "adapter_timeout_conflicts_with_vote"}
    if (job.get("tool_argument_protocol") is not None and status not in ("timeout", "error")
            and decision.get("tool_argument_protocol") != job["tool_argument_protocol"]):
        return {"status": "error", "follow": None, "reason": "tool_argument_protocol_mismatch"}
    if (job.get("specialist_protocol") is not None
            and decision.get("specialist_protocol") != job["specialist_protocol"]):
        return {"status": "error", "follow": None, "reason": "specialist_protocol_mismatch",
                "specialist_protocol": job["specialist_protocol"]}
    if (job.get("recovery_protocol") is not None
            and decision.get("recovery_protocol") != job["recovery_protocol"]):
        return {"status": "error", "follow": None, "reason": "recovery_protocol_mismatch",
                "recovery_protocol": job["recovery_protocol"]}
    if status == "timeout":
        result = {"status": "timeout", "follow": False}
    elif status == "error":
        result = {"status": "error", "follow": None}
    else:
        result = {"status": "answered", "follow": decision["follow"]}
    if job.get("specialist_protocol") is not None:
        result["specialist_protocol"] = job["specialist_protocol"]
    if job.get("recovery_protocol") is not None:
        result["recovery_protocol"] = job["recovery_protocol"]
    if "auth_mode" in decision:
        auth = decision["auth_mode"]
        if auth not in ("api_key", "subscription_oauth"):
            return {"status": "error", "follow": None, "reason": "invalid_auth_mode"}
        result["auth_mode"] = auth
    copy_usage(result, decision)
    return result


TRACE_DIRECTORIES = {
    "codex-sdk": "sdk-local-traces",
    "simple-agent": "simple-agent-local-traces",
    "pi-agent-session": "pi-agent-session-local-traces",
}


def append_trace_index(run_dir, record):
    """Index records are scalar metadata, including exits before the adapter can log."""
    try:
        with os.fdopen(os.open(run_dir / "index.jsonl", os.O_WRONLY | os.O_CREAT |
                              os.O_APPEND | os.O_NOFOLLOW, 0o600), "a", encoding="utf-8") as f:
            f.write(json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n")
    except OSError:
        print("Private trace index write failed; case result is unchanged.", file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm_dir", type=Path, help=argparse.SUPPRESS)
    p.add_argument("--dataset", type=Path, default=Path("."))
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--offset", type=int, default=0, help="Items already processed in this queue")
    p.add_argument("--stop-offset", type=int, help="Stop after this item in the same queue (default: count)")
    p.add_argument("--paper-only", action="store_true")
    p.add_argument("--sealed-batch01",type=Path,help="Use a trusted local copy of the exact historical Batch01 roster")
    p.add_argument("--case-timeout", type=int, default=300, help="Seconds allowed for one item (default: 300)")
    p.add_argument("--tool-argument-protocol", choices=("fail-fast-v1", "retry-once-v1", "strict-retry-once-v1"),
                   default="fail-fast-v1", help="Versioned Simple OAuth argument repair (default: fail-fast-v1)")
    p.add_argument("--local-trace", action="store_true", help="Keep private per-case traces in ignored processing/runtime")
    p.add_argument("--chart-diagnostics", action="store_true",
                   help="Enable payload-free local MCP chart failure categories; tool schema unchanged")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--preview", action="store_true", help="Print sample IDs without calling an agent")
    group.add_argument("--adapter", type=Path, help="Installed one-case agent executable")
    args = p.parse_args()
    if args.case_timeout <= 0:
        p.error("--case-timeout must be positive")
    if not 0 <= args.offset <= args.count or not 1 <= args.count <= 10000:
        p.error("require 1 <= count <= 10000 and 0 <= offset <= count")
    end = args.count if args.stop_offset is None else args.stop_offset
    if not args.offset <= end <= args.count:
        p.error("require offset <= stop-offset <= count")
    if args.adapter:
        adapter = args.adapter.resolve()
        if not (adapter.is_file() and os.access(adapter, os.X_OK)):
            p.error("--adapter must name an executable")
    from tasks.copy_trading import CopyTrading
    from tasks.copy_trading.mcp.meter import prepare_meter, read_meter
    from tasks.copy_trading.queue import task_queue, sealed_batch01_queue
    dataset = args.dataset.resolve()
    from tasks.copy_trading.mcp._data._history_layout import dataset_directory
    from tasks.copy_trading.release import COHORTS, MountError, ranked, verify_cohort, verify_files
    current = not args.sealed_batch01 and ranked(args.seed, args.count, args.paper_only)
    proof = None
    if current:
        try:
            verify_files(dataset_directory(dataset))
        except MountError as exc:
            p.error(str(exc))
    else:
        print("Exploratory or archival queue: outside the ranked paper cohorts.", file=sys.stderr)
    task = CopyTrading.from_dataset(dataset)
    if args.sealed_batch01:
        if args.seed!=42 or not args.paper_only:
            p.error("the sealed Batch01 roster requires --seed 42 --paper-only")
        rows=sealed_batch01_queue(task,args.sealed_batch01,offset=args.offset,count=args.count)
    elif current:
        rows = task_queue(task, seed=args.seed, count=args.count, paper_only=True)
        try:
            proof = verify_cohort(task, rows, args.count)
        except MountError as exc:
            p.error(str(exc))
        print(f"Release check: {proof['protocol']}, {COHORTS[args.count][0]}/{args.count} "
              "identity pairs available.", file=sys.stderr, flush=True)
        rows = rows[args.offset:]
    else:
        rows=task_queue(task,seed=args.seed,count=args.count,offset=args.offset,paper_only=args.paper_only)
    arm = json.loads((args.arm_dir / "config.json").read_text())
    if arm["harness"] in ("simple-agent", "pi-agent-session", "codex-sdk"):
        print("Decision protocol: optional-delegation-v1", file=sys.stderr)
    if args.tool_argument_protocol != "fail-fast-v1" and (
            arm["harness"] != "simple-agent" or arm["model"] not in ("gpt-6-luna", "gpt-6.2-sol", "gpt-6.2-astra", "gpt-6.3-astra")):
        p.error("argument repair requires a Simple OAuth arm")
    specialist_protocol = None
    if arm["harness"] == "simple-agent" and arm["model"] == "step-5":
        from tasks.copy_trading.agent.specialist_protocol import LEGACY_JSON_V1, SPECIALIST_PROTOCOLS
        chosen = os.environ.get("MEMEBENCH_SIMPLE_SPECIALIST_PROTOCOL", LEGACY_JSON_V1)
        if chosen not in SPECIALIST_PROTOCOLS:
            p.error("Unknown Step-5 specialist protocol")
        if chosen != LEGACY_JSON_V1:
            specialist_protocol = chosen
    recovery_protocol = None
    if arm["harness"] == "pi-agent-session" and arm["model"] == "step-5":
        pi_recover = os.environ.get("MEMEBENCH_PI_STEP5_RECOVERY", "0")
        if pi_recover not in ("0", "1"):
            p.error("MEMEBENCH_PI_STEP5_RECOVERY must be 0 or 1")
        if pi_recover == "1":
            if not args.chart_diagnostics:
                p.error("Step-5 Pi recovery requires --chart-diagnostics")
            recovery_protocol = "pi-step5-recovery-v1"
    pi_relay = None
    if not args.preview and arm["harness"] == "pi-agent-session":
        pi_relay = "serial" if arm["model"] == "step-5" else os.environ.get("MEMEBENCH_PI_MCP_RELAY", "parallel")
        if pi_relay not in {"serial", "parallel"}:
            p.error("MEMEBENCH_PI_MCP_RELAY must be serial or parallel")
        pi_relay += "-v1"
    trace_dir = None
    if args.local_trace and not args.preview:
        if arm["harness"] not in TRACE_DIRECTORIES:
            p.error("--local-trace requires a supported built-in adapter")
        parent = ROOT / "processing" / "runtime" / TRACE_DIRECTORIES[arm["harness"]]
        if parent.resolve() != parent:
            p.error("local trace directory must stay inside processing/runtime")
        parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        trace_dir = Path(tempfile.mkdtemp(prefix="run-", dir=parent))
        print(f"Local benchmark traces: {trace_dir.relative_to(ROOT)}", file=sys.stderr, flush=True)
        append_trace_index(trace_dir, {"event": "run", "harness": arm["harness"],
                                      "model": arm["model"], "effort": arm["reasoning_effort"],
                                      "seed": args.seed, "count": args.count, "offset": args.offset,
                                      "stop_offset": end, "paper_only": args.paper_only,
                                      "case_timeout_seconds": args.case_timeout,
                                      **({"mcp_relay": pi_relay} if pi_relay else {})})
    errors = 0
    for item, row in enumerate(islice(rows, end - args.offset), start=args.offset + 1):
        out = {"item": item, "sample_id": row["sample_id"]}
        if specialist_protocol is not None:
            out["specialist_protocol"] = specialist_protocol
        if recovery_protocol is not None:
            out["recovery_protocol"] = recovery_protocol
        if args.tool_argument_protocol != "fail-fast-v1":
            out["tool_argument_protocol"] = args.tool_argument_protocol
        if not args.preview:
            if pi_relay:
                out["mcp_relay"] = pi_relay
            if proof:
                out["release"] = proof
            with tempfile.TemporaryDirectory(prefix="memebench-case-") as tmp:
                config = Path(tmp) / "mcp.json"
                row_group, row_offset, _ = task.evaluation.issued[row["sample_id"]]
                binding = secrets.token_hex(16)
                meter = prepare_meter(Path(tmp), binding)
                common = ["-m", "tasks.copy_trading.mcp", "--dataset", str(dataset),
                          "--row-group", str(row_group), "--row-offset", str(row_offset),
                          "--sample-id", row["sample_id"], "--run-binding", binding]
                if meter is not None:
                    common.extend(["--call-meter", str(meter)])
                roles = {r: {"transport": "stdio", "command": sys.executable,
                             "args": common + ["--role", r] +
                                     (["--chart-diagnostics"] if args.chart_diagnostics else [])}
                         for r in ("coin", "wallet", "timing")}
                config.write_text(json.dumps({"roles": roles})); config.chmod(0o600)
                job = {"model": arm["model"], "effort": arm["reasoning_effort"], "harness": arm["harness"],
                       "mcp_config": str(config), "case_timeout_seconds": args.case_timeout}
                if specialist_protocol is not None:
                    job["specialist_protocol"] = specialist_protocol
                if recovery_protocol is not None:
                    job["recovery_protocol"] = recovery_protocol
                if args.tool_argument_protocol != "fail-fast-v1":
                    job["tool_argument_protocol"] = args.tool_argument_protocol
                if trace_dir is not None:
                    job["local_trace"] = {"path": str(trace_dir / f"{item:05}.jsonl"),
                                          "item": item, "sample_id": row["sample_id"]}
                    append_trace_index(trace_dir, {"event": "case_started", **out})
                # Give the built-in SDK and Pi adapter one parent-owned scratch
                # tree; preserve the behavior of separately installed adapters.
                case_tmp = (Path(tmp) if arm["harness"] == "agy" or adapter in (
                    ROOT / "benchmarks/copy_trading/pi-agent-session+GPT-6-Luna-Medium/adapter.mjs",
                    ROOT / "benchmarks/copy_trading/codex-sdk+GPT-6-Luna-Medium/agent/run.mjs") else None)
                out.update(run_case(adapter, job, args.case_timeout, case_tmp=case_tmp))
                out.update(read_meter(meter, binding))
                if arm["model"] == "step-5":
                    # A pinned Step-5 arm has no subscription or alternate provider route.
                    if out.get("auth_mode", "api_key") != "api_key":
                        out.update(status="error", follow=None, reason="auth_mode_mismatch")
                    out["auth_mode"] = "api_key"
                if trace_dir is not None:
                    transcript = trace_dir / f"{item:05}.jsonl"
                    append_trace_index(trace_dir, {"event": "case_finished", **out, "trace":
                                          transcript.name if transcript.is_file() else None})
                errors = errors + 1 if out["status"] == "error" else 0
        print(json.dumps(out, separators=(",", ":")), flush=True)
        if errors >= 3:
            sys.exit("Stopped after three consecutive adapter errors; inspect local logs before resuming.")


if __name__ == "__main__":
    main()
