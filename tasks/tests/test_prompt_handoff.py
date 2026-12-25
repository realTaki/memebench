"""Native Harbor hands the exact effective task block to every configured Harness."""
from hashlib import sha256
from pathlib import Path
import asyncio
import json
import shlex
import tempfile
import unittest
from types import SimpleNamespace
from harbor.models.task.task import Task
from tasks._harbor.harbor_agent import LunaHarness,LunaModelingHarness

TASKS=Path(__file__).resolve().parents[1]

class Handoff(unittest.TestCase):
    def test_same_sanitized_optional_templates(self):
        header="## Optional reference method and prompt templates (sanitized examples)"
        appendices=[(TASKS/mode/"harbor/instruction.md").read_text().split(header,1)[1]
                    for mode in ("copy_trading_zeroshot","copy_trading_modeling")]
        self.assertEqual(*appendices)
        self.assertEqual(appendices[0].count("```text"),6)
        self.assertIn("ignore",appendices[0])
        self.assertIn("no filled-in examples",appendices[0])
        for reference in ("http://","https://","arxiv","ssrn","github"):
            self.assertNotIn(reference,appendices[0].lower())

    def test_real_harbor_instruction_argument_is_forwarded(self):
        for mode,Agent in (("copy_trading_zeroshot",LunaHarness),("copy_trading_modeling",LunaModelingHarness)):
            task=Task(TASKS/mode/"harbor")
            original=task.instruction.replace("{{SEED}}","42").replace("{{SIZE}}","200").replace("{{FIT_SECONDS}}","1800").replace("{{LIVE_SECONDS}}","6000")
            profiles=[(h,"gpt-6-luna") for h in ("simple-agent","pi-agent-session","codex-sdk")]
            if mode=="copy_trading_modeling":profiles.append(("simple-agent","gpt-6.1-terra"))
            for h,model in profiles:
                digests=[]
                for text in (original,original+"\nFixture-only harmless extra line.\n"):
                    with tempfile.TemporaryDirectory() as tmp:
                        expected=sha256(text.encode()).hexdigest()
                        # Exercise the actual Harbor agent run() path without a model/environment.
                        a=object.__new__(Agent)
                        a.logs_dir=Path(tmp);a.harness=h;a.model_name=model;a.task_instruction_version="paper-aligned-copy-pnl-v3";a.task_instruction_sha256=expected
                        a.seed=42;a.size=200
                        class Env:
                            async def exec(self,command,cwd=None):
                                delivered=json.loads(shlex.split(command)[2])
                                self_outer.assertEqual(delivered["task_instruction"],text)
                                self_outer.assertEqual(delivered["model"],model)
                                self_outer.assertEqual(delivered["task_instruction_sha256"],expected)
                                digests.append(sha256(delivered["task_instruction"].encode()).hexdigest())
                                receipt={"status":"complete" if mode=="copy_trading_modeling" else "answered","auth_mode":"subscription_oauth","usage":{},"task_instruction_sha256":expected}
                                return SimpleNamespace(return_code=0,stdout=json.dumps(receipt),stderr="")
                        self_outer=self
                        asyncio.run(a.run(text,Env(),SimpleNamespace()))
                        with self.assertRaises(ValueError):a.instruction_job(text+"unexpected replacement")
                self.assertNotEqual(*digests)
if __name__=="__main__":unittest.main()
