"""Offline regression: the real Simple adapter consumes the canonical Harbor prompt."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from tasks._harbor.session_log import SessionLog
import unittest
from unittest.mock import patch

import anyio

from tasks.copy_trading_zeroshot.agent.auth import Stop
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS, SHARED_TOOLS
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

    def execute(self, instruction, *, harbor=True, checkpoint=False):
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
        budgets = []

        def with_roles(_path, _selected, _registry, body):
            return anyio.run(body, handles)

        def native_provider(args, *, input, **kwargs):
            self.assertEqual(args[-2:], ["simple_agent", "parent"])
            envelope = json.loads(input)
            body = envelope["body"] if harbor else envelope
            if harbor:
                self.assertIn("budget", envelope)
                budgets.append(envelope["budget"])
                self.assertEqual(envelope["budget"] is None,len(captured)==0)
            captured.append(body)
            self.assertEqual(body["model"], "gpt-6-luna")
            self.assertEqual(body["reasoning"]["effort"], "medium")
            extra = {}
            actual_input = body["input"]
            if len(captured) == 1 or checkpoint and len(captured)==2:
                if len(captured)==2:
                    self.assertEqual(budgets[-1]["tokens"],255616)
                    actual_input=[body["input"][0],{"role":"user","content":"Synthetic context checkpoint"}]
                    extra.update(compacted_input=actual_input,summary_usage={"input":100,"output":8,"cached_input":20,"total":108})
                response = [{"type": "function_call", "namespace": "memebench",
                             "name": "token_metadata", "arguments": "{}", "call_id": f"metadata-{len(captured)}"}]
            else:
                self.assertEqual(body["input"][-1]["type"], "function_call_output")
                if checkpoint:
                    self.assertEqual(body["input"][1]["content"],"Synthetic context checkpoint")
                    self.assertEqual(len(body["input"]),4)
                response = [{"type": "message", "role": "assistant",
                             "content": [{"type": "output_text", "text": '{"prediction":true}'}]}]
            usage={"input":250000,"output":5616,"cached_input":4,"total":255616} if checkpoint and len(captured)==1 else {"input":10,"output":2,"cached_input":4,"total":12}
            if harbor:
                extra["context_budget"]={"tokens":usage["total"],"input_tokens":usage["input"],
                    "through":len(actual_input)+len(response),"input_items":len(actual_input)}
            stdout=json.dumps({"auth_mode":"subscription_oauth","output":response,"usage":usage,**extra})
            return subprocess.CompletedProcess(args, 0, stdout, "")

        out = io.StringIO()
        with tempfile.TemporaryDirectory(prefix="simple-session-evidence-") as directory:
            path=Path(directory)/"session.jsonl";path.touch(mode=0o600)
            files=Path(directory)/"session-files";files.mkdir(mode=0o700)
            with (patch.dict(os.environ, {"MEMEBENCH_HARBOR": "1" if harbor else "0",
                                          "MEMEBENCH_SIMPLE_AUTH": "oauth"}, clear=True),
                  patch.object(self.adapter,"SessionLog",side_effect=lambda:SessionLog(path,files)),
                  patch.object(self.adapter, "with_roles", side_effect=with_roles),
                  patch.object(self.adapter.subprocess, "run", side_effect=native_provider),
                  patch("sys.stdin", io.StringIO(json.dumps(job))),
                  contextlib.redirect_stdout(out)):
                self.adapter.main()
            if harbor:
                rows=[json.loads(line) for line in path.read_text().splitlines()]
                self.assertEqual([r["seq"] for r in rows],list(range(1,len(rows)+1)))
                self.assertEqual(rows[0]["event"],"task_instruction")
                self.assertEqual(rows[0]["text"],instruction)
                self.assertEqual(len([r for r in rows if r["event"]=="task_instruction"]),1)
                self.assertTrue(any(r["event"]=="tool_call" and r["name"]=="token_metadata" for r in rows))
                self.assertTrue(any(r["event"]=="tool_result" and "synthetic-token" in json.dumps(r["result"]) for r in rows))
                self.assertTrue(any(r["event"]=="assistant_message" and '{"prediction":true}' in r["content"][0]["text"] for r in rows))
                self.assertEqual(rows[-1]["event"],"harness_end")
        receipt = json.loads(out.getvalue())
        self.assertTrue(receipt["follow"])
        self.assertEqual(receipt["usage"]["metered_requests"], 4 if checkpoint else 2)
        self.assertEqual(len(captured), 3 if checkpoint else 2)
        self.assertEqual(handles["coin"].calls, [("token_metadata", {})]*(2 if checkpoint else 1))
        if checkpoint:
            self.assertEqual(receipt["usage"]["context_compactions"],1)
            self.assertEqual(receipt["usage"]["requests"],4)
            self.assertEqual(receipt["usage"]["input_tokens"],250120)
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

    def test_compacted_context_reaches_next_real_loop_turn(self):
        text=INSTRUCTION.read_text()
        payloads,receipt=self.execute(text,checkpoint=True)
        self.assertTrue(all(p["instructions"]==text for p in payloads))
        self.assertEqual(receipt["task_instruction_sha256"],digest(text))

    def test_missing_or_mismatched_prompt_fails_before_transport(self):
        with patch.dict(os.environ, {"MEMEBENCH_HARBOR": "1"}, clear=True):
            for job in ({}, {"task_instruction": "instruction"},
                        {"task_instruction": "instruction", "task_instruction_sha256": "0" * 64},
                        {"task_instruction": " ", "task_instruction_sha256": digest(" ")}):
                with self.assertRaises(Stop):
                    self.adapter.task_instruction_from_job(job)

if __name__ == "__main__":
    unittest.main()
