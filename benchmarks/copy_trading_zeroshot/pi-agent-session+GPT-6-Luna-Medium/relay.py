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
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS, role_registry, EvidenceTimeout
from tasks.copy_trading_zeroshot.agent.mcp_client import with_roles, tool_failure_diagnostics
from tasks.copy_trading_zeroshot.agent.prompts import case_observation
from tasks.copy_trading_zeroshot.agent.runner import NS, PARENT_POLICY, delegated_specs, tool_output


def failure_kinds(error):
    if isinstance(error, BaseExceptionGroup):
        return sorted({kind for child in error.exceptions for kind in failure_kinds(child)})
    return ["evidence_timeout" if isinstance(error, EvidenceTimeout) else
            "broken_resource" if isinstance(error, anyio.BrokenResourceError) else
            "end_of_stream" if isinstance(error, anyio.EndOfStream) else "tool_error"]


def emit(obj):
    print(json.dumps(obj, allow_nan=False), flush=True)


async def serve(handles, *, parallel=False):
    specs = {r: delegated_specs(role_registry(r, h)) for r, h in handles.items()}
    parent_observation = case_observation(handles["coin"].observation["user"])
    emit({"parent": PARENT_POLICY + parent_observation, "parent_observation": parent_observation, "roles": {r: {"system": h.observation["system"],
          "user": case_observation(h.observation["user"]), "tools": list(specs[r].values())}
          for r, h in handles.items()}})
    # Parent calls use an existing bound data source, not a specialist session.
    handles = {**handles, "main": handles["coin"]}
    specs["main"] = specs["coin"]
    async def dispatch(m):
        role, name = m["role"], m["name"]
        if role not in specs or name not in specs[role]:
            raise ValueError("Invalid relay binding")
        envelope = {"id": m["id"], "role": role}
        tool_started = time.monotonic()
        try:
            parts = await tool_output({"namespace": NS, "name": name, "arguments": json.dumps(m["args"])},
                                      specs[role], handles[role], delegated=True)
        except Exception as error:
            kinds = failure_kinds(error)
            diagnostics = tool_failure_diagnostics(error)
            print("Pi MCP diagnostic: " + json.dumps({
                "role": role, "tool": name, "kinds": kinds,
                "tool_elapsed_ms": round((time.monotonic() - tool_started) * 1000),
                "tool_diagnostics": diagnostics,
            }, sort_keys=True), file=sys.stderr, flush=True)
            # Diagnostics are operator-only. An exception from the trusted
            # relay is a failed case, not a correctable model request.
            if "evidence_timeout" in kinds:
                category = "evidence_timeout"
            elif {"broken_resource", "end_of_stream"}.intersection(kinds):
                category = "transport_closed"
            elif any(d["phase"] == "output_policy" for d in diagnostics):
                category = "output_policy"
            else:
                category = "tool_error"
            emit({**envelope, "relay_error": category})
            return False
        emit({**envelope, "parts": parts,
              "argument_rejected": getattr(parts, "argument_rejected", False)})
        return True

    if not parallel:
        while line := await anyio.to_thread.run_sync(sys.stdin.readline):
            if not await dispatch(json.loads(line)):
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
            m = json.loads(line)
            role, request_id = m["role"], m["id"]
            if role not in handles or role in busy or type(request_id) is not int or request_id <= last_id:
                raise ValueError("Invalid parallel relay request")
            last_id = request_id
            busy.add(role)
            tasks.start_soon(one, m)


def main():
    args=sys.argv[1:]
    parallel=args[:1]==["--parallel"]
    if parallel:
        args=args[1:]
    with tempfile.TemporaryDirectory(prefix="memebench-pi-relay-") as tmp:
        if args == ["--self-test"]:
            binding = uuid4().hex
            config = Path(tmp) / "roles.json"
            config.write_text(json.dumps({"roles": {r: {"transport": "stdio", "command": sys.executable,
                "args": ["-m", "tasks.copy_trading_zeroshot.synthetic_example", "--bridge", r, binding]}
                for r in ROLE_TOOLS}}))
            config.chmod(0o600)
        elif len(args) == 1:
            config = Path(args[0])
        else:
            raise ValueError("Expected owner-provided MCP config")
        try:
            with_roles(config, tuple(ROLE_TOOLS), ROLE_TOOLS,
                       lambda handles: serve(handles, parallel=parallel))
        except Exception as error:
            print("Pi relay lifecycle diagnostic: " + json.dumps({
                "stage": "relay_lifecycle", "kinds": failure_kinds(error),
            }, sort_keys=True), file=sys.stderr, flush=True)
            raise SystemExit(1) from None


if __name__ == "__main__":
    main()
