"""Offline regression: the real Simple adapter consumes the canonical Harbor prompt."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import anyio

from tasks.copy_trading_zeroshot.agent.auth import Stop
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS, SHARED_TOOLS
from tasks.copy_trading_zeroshot.agent.runner import PARENT_POLICY
from tasks.copy_trading_zeroshot.mcp.schema import tool_specs

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/adapter.py"
INSTRUCTION = ROOT / "tasks/copy_trading_zeroshot/harbor/instruction.md"


def load_adapter():
    spec = importlib.util.spec_from_file_location("simple_prompt_adapter", ADAPTER)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    return adapter


class Handle:
    tool_schemas = tool_specs(SHARED_TOOLS)

    def __init__(self, role):
        self.observation = {
            "role": role,
            "system": role,
            "user": 'An invented case.\nObservation: {"first_trade":{"amount_usd":1}}',
            "allow_reply_text": True,
            "run_binding": "synthetic_shared_binding",
        }
        self.calls = []

    async def call(self, name, **args):
        self.calls.append((name, args))
        return {"rows": [{"name": "synthetic-token"}], "count": 1, "next_offset": None}


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class SimplePrompt(unittest.TestCase):
    def setUp(self):
        self.adapter = load_adapter()

    def execute(self, instruction, *, harbor=True):
        handles = {role: Handle(role) for role in ROLE_TOOLS}
        job = {"model": "gpt-6-luna", "effort": "medium", "harness": "simple-agent",
               "mcp_config": "synthetic.json", "case_timeout_seconds": 300}
        if instruction is not None:
            job.update(task_instruction=instruction, task_instruction_sha256=digest(instruction),
                       task_instruction_version="fixture-v1")
        # Exercise the real adapter, real run_parent, real tool dispatch and
        # final Boolean parsing. Only the MCP handles and native provider
        # subprocess are synthetic, so actual network/model calls are zero.
        captured = []

        def with_roles(_path, _selected, _registry, body):
            return anyio.run(body, handles)

        def native_provider(args, *, input, **kwargs):
            self.assertEqual(args[-2:], ["simple_agent", "parent"])
            body = json.loads(input)
            captured.append(body)
            self.assertEqual(body["model"], "gpt-6-luna")
            self.assertEqual(body["reasoning"]["effort"], "medium")
            if len(captured) == 1:
                response = [{"type": "function_call", "namespace": "memebench",
                             "name": "token_metadata", "arguments": "{}", "call_id": "metadata"}]
            else:
                self.assertEqual(body["input"][-1]["type"], "function_call_output")
                response = [{"type": "message", "role": "assistant",
                             "content": [{"type": "output_text", "text": '{"prediction":true}'}]}]
            stdout = json.dumps({"auth_mode": "subscription_oauth", "output": response,
                                 "usage": {"input": 10, "output": 2, "cached_input": 4,
                                           "total": 12}})
            return subprocess.CompletedProcess(args, 0, stdout, "")

        out = io.StringIO()
        with (patch.dict(os.environ, {"MEMEBENCH_HARBOR": "1" if harbor else "0",
                                      "MEMEBENCH_SIMPLE_AUTH": "oauth"}, clear=True),
              patch.object(self.adapter, "with_roles", side_effect=with_roles),
              patch.object(self.adapter.subprocess, "run", side_effect=native_provider),
              patch("sys.stdin", io.StringIO(json.dumps(job))),
              contextlib.redirect_stdout(out)):
            self.adapter.main()
        receipt = json.loads(out.getvalue())
        self.assertTrue(receipt["follow"])
        self.assertEqual(receipt["usage"]["metered_requests"], 2)
        self.assertEqual(len(captured), 2)
        self.assertEqual(handles["coin"].calls, [("token_metadata", {})])
        return captured, receipt

    def test_exact_canonical_instruction_and_mutation(self):
        original = INSTRUCTION.read_bytes().decode("utf-8")
        mutation = original + "\nHarmless offline fixture line.\n"
        first, receipt = self.execute(original)
        second, changed = self.execute(mutation)
        for payload in first:
            self.assertEqual(payload["instructions"], original)
        for payload in second:
            self.assertEqual(payload["instructions"], mutation)
        self.assertEqual(receipt["task_instruction_sha256"], digest(original))
        self.assertEqual(changed["task_instruction_sha256"], digest(mutation))
        self.assertEqual(receipt["task_instruction_version"], "fixture-v1")
        self.assertNotEqual(receipt["task_instruction_sha256"], changed["task_instruction_sha256"])
        # Changing only the task block must not perturb the observation or
        # native reference agent tools, response schema, model or effort.
        a, b = dict(first[0]), dict(second[0])
        del a["instructions"], b["instructions"]
        self.assertEqual(a, b)

    def test_missing_or_mismatched_prompt_fails_before_transport(self):
        with patch.dict(os.environ, {"MEMEBENCH_HARBOR": "1"}, clear=True):
            for job in ({}, {"task_instruction": "instruction"},
                        {"task_instruction": "instruction", "task_instruction_sha256": "0" * 64},
                        {"task_instruction": " ", "task_instruction_sha256": digest(" ")}):
                with self.assertRaises(Stop):
                    self.adapter.task_instruction_from_job(job)

    def test_legacy_nonharbor_fallback_unchanged(self):
        payloads, receipt = self.execute(None, harbor=False)
        expected = PARENT_POLICY + ("\nYou have up to 300 seconds total for this case, "
                                    "including any subagent work. Manage that time yourself and return your decision before the deadline.")
        self.assertTrue(all(p["instructions"] == expected for p in payloads))
        self.assertNotIn("task_instruction_sha256", receipt)


if __name__ == "__main__":
    unittest.main()
