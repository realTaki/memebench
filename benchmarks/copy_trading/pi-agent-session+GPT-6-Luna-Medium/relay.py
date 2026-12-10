"""Trusted transport for the pinned Pi arm. Only model-facing tool results leave this process."""
import json
from pathlib import Path
import sys
import tempfile
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import anyio
from tasks.copy_trading.agent.contract import ROLE_TOOLS, role_registry
from tasks.copy_trading.agent.mcp_client import with_roles
from tasks.copy_trading.agent.prompts import delegated_observation
from tasks.copy_trading.agent.runner import NS, PARENT_POLICY, delegated_specs, evidence_choices, tool_output


def emit(obj):
    print(json.dumps(obj, allow_nan=False), flush=True)


async def serve(handles):
    specs = {r: delegated_specs(role_registry(r, h)) for r, h in handles.items()}
    emit({"parent": PARENT_POLICY, "roles": {r: {"system": h.observation["system"],
          "user": delegated_observation(r, h.observation["user"]), "tools": list(specs[r].values())}
          for r, h in handles.items()}})
    ledgers = {r: {} for r in handles}
    while line := await anyio.to_thread.run_sync(sys.stdin.readline):
        if len(line) > 8192:
            raise ValueError("Oversized call")
        m = json.loads(line)
        role, name = m["role"], m["name"]
        parts = await tool_output({"namespace": NS, "name": name, "arguments": json.dumps(m["args"])},
                                  specs[role], handles[role], delegated=True)
        ledger = ledgers[role]
        before = len(ledger)
        parts = evidence_choices(name, parts, ledger)
        if len(ledger) == before:
            key = "e" + str(before + 1)
            ledger[key] = {"tool": name, "field": "page_unavailable", "value": True}
            parts.append({"type": "input_text", "text": "Evidence citations: " + json.dumps({key: ledger[key]})})
        emit(parts)


def main():
    with tempfile.TemporaryDirectory(prefix="memebench-pi-relay-") as tmp:
        if sys.argv[1:] == ["--self-test"]:
            binding = uuid4().hex
            config = Path(tmp) / "roles.json"
            config.write_text(json.dumps({"roles": {r: {"transport": "stdio", "command": sys.executable,
                "args": ["-m", "tasks.copy_trading.synthetic_example", "--bridge", r, binding]}
                for r in ROLE_TOOLS}}))
            config.chmod(0o600)
        elif len(sys.argv) == 2:
            config = Path(sys.argv[1])
        else:
            raise ValueError("Expected owner-provided MCP config")
        with_roles(config, tuple(ROLE_TOOLS), ROLE_TOOLS, serve)


if __name__ == "__main__":
    main()
