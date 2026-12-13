"""Trusted transport for the pinned Pi arm. Only model-facing tool results leave this process."""
import json
from pathlib import Path
import sys
import tempfile
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import anyio
from tasks.copy_trading.agent.contract import ROLE_TOOLS, role_registry, EvidenceTimeout
from tasks.copy_trading.agent.mcp_client import with_roles, tool_failure_diagnostics
from tasks.copy_trading.agent.prompts import case_observation, delegated_observation
from tasks.copy_trading.agent.runner import NS, PARENT_POLICY, delegated_specs, evidence_choices, tool_output


def failure_kinds(error):
    if isinstance(error, BaseExceptionGroup):
        return sorted({kind for child in error.exceptions for kind in failure_kinds(child)})
    return ["evidence_timeout" if isinstance(error, EvidenceTimeout) else
            "broken_resource" if isinstance(error, anyio.BrokenResourceError) else
            "end_of_stream" if isinstance(error, anyio.EndOfStream) else "tool_error"]


def emit(obj):
    print(json.dumps(obj, allow_nan=False), flush=True)


async def serve(handles, *, fail_fast=False, recover_chart=False, parallel=False):
    specs = {r: delegated_specs(role_registry(r, h)) for r, h in handles.items()}
    emit({"parent": PARENT_POLICY + case_observation(handles["coin"].observation["user"]), "roles": {r: {"system": h.observation["system"],
          "user": delegated_observation(r, h.observation["user"]), "tools": list(specs[r].values())}
          for r, h in handles.items()}})
    # Parent calls use an existing bound data source, not a specialist session.
    handles = {**handles, "main": handles["coin"]}
    specs["main"] = specs["coin"]
    ledgers = {r: {} for r in handles}
    chart_retry_used = False
    async def dispatch(m):
        nonlocal chart_retry_used
        role, name = m["role"], m["name"]
        tool_started = time.monotonic()
        try:
            parts = await tool_output({"namespace": NS, "name": name, "arguments": json.dumps(m["args"])},
                                      specs[role], handles[role], delegated=True)
        except Exception as error:
            if not fail_fast:
                # OAuth keeps its original re-raise/cleanup path; diagnostics stay
                # on stderr and never enter evidence or the model-facing stream.
                kinds = failure_kinds(error)
                print("Pi OAuth relay diagnostic: " + json.dumps({
                    "role": role if role in specs else "unknown",
                    "tool": name if name in specs.get(role, {}) else "unknown",
                    "stage": "tool_output", "kinds": kinds,
                    "tool_elapsed_ms": round((time.monotonic() - tool_started) * 1000),
                    "tool_diagnostics": tool_failure_diagnostics(error),
                }, sort_keys=True), file=sys.stderr, flush=True)
                raise
            # Operator-only fixed enums; keep relay/model-facing bytes unchanged.
            diagnostics = tool_failure_diagnostics(error)
            if diagnostics:
                print("Pi MCP tool diagnostic: " + json.dumps(diagnostics, sort_keys=True), file=sys.stderr)
            # Only pre-read parameter/size failures are retryable, and only once
            # under a separately tagged protocol. Cutoff/renderer/unknown errors
            # retain the original terminal behavior.
            candidate = diagnostics[0] if len(diagnostics) == 1 else {}
            if (recover_chart and not chart_retry_used and name == "token_candlestick_chart"
                    and candidate.get("tool") == name
                    and candidate.get("phase") == "execute" and candidate.get("kind") == "ValueError"
                    and candidate.get("chart_category") in {"parameter_dependency", "parameter_value", "size"}):
                chart_retry_used = True
                emit({"relay_error": {"kind": "tool_error", "role": role, "tool": name,
                                     "recoverable": True, "chart_category": candidate["chart_category"]}})
                return True
            # One typed terminal transport record, not evidence and not a model-facing page.
            emit({"relay_error": {"kind": "evidence_timeout" if isinstance(error, EvidenceTimeout) else "tool_error",
                                 "role": role if role in specs else "unknown",
                                 "tool": name if name in specs.get(role, {}) else "unknown"}})
            return False
        if getattr(parts, "argument_rejected", False):
            # Keep an invalid request distinct from a page that was unavailable.
            feedback = {"argument_rejected": True, "parts": parts}
            if parallel:
                feedback.update(id=m["id"], role=role)
            emit(feedback)
            return True
        if role != "main":
            ledger = ledgers[role]
            before = len(ledger)
            parts = evidence_choices(name, parts, ledger)
            if len(ledger) == before:
                key = "e" + str(before + 1)
                ledger[key] = {"tool": name, "field": "page_unavailable", "value": True}
                parts.append({"type": "input_text", "text": "Evidence citations: " + json.dumps({key: ledger[key]})})
        emit({"id": m["id"], "role": role, "parts": parts} if parallel else parts)
        return True

    def parse(line):
        if len(line) > 8192:
            raise ValueError("Oversized call")
        return json.loads(line)

    if not parallel:
        while line := await anyio.to_thread.run_sync(sys.stdin.readline):
            if not await dispatch(parse(line)):
                return
        return

    busy = set()
    last_id = 0

    async def one(m):
        try:
            await dispatch(m)
        finally:
            busy.remove(m["role"])

    async with anyio.create_task_group() as tasks:
        while line := await anyio.to_thread.run_sync(sys.stdin.readline, abandon_on_cancel=True):
            m = parse(line)
            role, request_id = m["role"], m["id"]
            if role not in handles or role in busy or type(request_id) is not int or request_id <= last_id:
                raise ValueError("Invalid parallel relay request")
            last_id = request_id
            busy.add(role)
            tasks.start_soon(one, m)


def main():
    args=sys.argv[1:]
    fail_fast=args[:1]==["--fail-fast"]
    if fail_fast: args=args[1:]
    recover_chart=args[:1]==["--recover-chart"]
    if recover_chart:
        assert fail_fast, "chart recovery requires the Step-5 fail-fast relay"
        args=args[1:]
    parallel=args[:1]==["--parallel"]
    if parallel:
        if fail_fast:
            raise ValueError("Parallel relay is not available for Step-5")
        args=args[1:]
    with tempfile.TemporaryDirectory(prefix="memebench-pi-relay-") as tmp:
        if args == ["--self-test"]:
            binding = uuid4().hex
            config = Path(tmp) / "roles.json"
            config.write_text(json.dumps({"roles": {r: {"transport": "stdio", "command": sys.executable,
                "args": ["-m", "tasks.copy_trading.synthetic_example", "--bridge", r, binding]}
                for r in ROLE_TOOLS}}))
            config.chmod(0o600)
        elif len(args) == 1:
            config = Path(args[0])
        else:
            raise ValueError("Expected owner-provided MCP config")
        try:
            with_roles(config, tuple(ROLE_TOOLS), ROLE_TOOLS,
                       lambda handles: serve(handles,fail_fast=fail_fast,recover_chart=recover_chart,parallel=parallel))
        except Exception as error:
            if not fail_fast:
                # Transport/task-group failures can arise outside a tool call.
                # Do not attribute those to the last tool or specialist.
                print("Pi OAuth lifecycle diagnostic: " + json.dumps({
                    "stage": "relay_lifecycle", "kinds": failure_kinds(error),
                }, sort_keys=True), file=sys.stderr, flush=True)
            raise


if __name__ == "__main__":
    main()
