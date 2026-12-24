"""Zero-model actual local shell success/failure, unchanged tool response."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tasks.copy_trading_zeroshot.agent import runner,local_trace
from tasks._harbor.zeroshot_job import prepare


class NativeToolTrace(unittest.TestCase):
    def test_real_local_shell_response_identical_with_observation(self):
        cases=[
            ("python3 -c \"print('rows 3'); print('sk-fixture-secret-1234567890')\"",0),
            ("python3 -c \"import sys; print('ModuleNotFoundError fixture',file=sys.stderr); sys.exit(7)\"",7),
        ]
        with TemporaryDirectory() as tmp:
            root=Path(tmp);log=root/"native-tools.jsonl"
            with patch.dict(os.environ,{"MEMEBENCH_HARBOR":"1"}),patch.object(local_trace,"NATIVE_PATH",log), \
                 patch.object(runner,"Path",side_effect=lambda p: root if p=="/work" else Path(p)), \
                 patch.object(runner,"uuid4",return_value=SimpleNamespace(hex="fixture")):
                for command,code in cases:
                    log.unlink(missing_ok=True)
                    before=runner.local_shell(command)
                    log.touch(mode=0o600)
                    after=runner.local_shell(command)
                    self.assertEqual(before,after)
                    self.assertEqual(after["exit_code"],code)
                    rows=[json.loads(l) for l in log.read_text().splitlines()]
                    self.assertEqual([r["event"] for r in rows],["tool_start","tool_end"])
                    self.assertEqual(rows[0]["id"],rows[1]["id"])
                    self.assertIn("python3",rows[0]["command"]["shape"])
                    self.assertEqual(rows[1]["exit_code"],code)
                    self.assertEqual(rows[1]["is_error"],bool(code))
                    self.assertEqual(rows[1]["stdout"]["bytes"],after["stdout_bytes"])
                    self.assertEqual(rows[1]["stderr"]["bytes"],after["stderr_bytes"])
                    self.assertNotIn("sk-fixture-secret",log.read_text())
                    if code:self.assertIn("ModuleNotFoundError",rows[1]["stderr"]["errors"])
                    else:self.assertEqual(rows[1]["stdout"]["aggregates"],[{"name":"rows","value":"3"}])

    def test_native_harbor_collects_diagnostic_without_changing_deadline(self):
        from harbor.models.task.config import TaskConfig
        import tomllib
        template=Path(__file__).resolve().parents[1]/"copy_trading_zeroshot/harbor"
        with TemporaryDirectory() as tmp:
            target=Path(tmp)/"real"
            prepare(template,target,[1],size=1,persistent=True,provider=True,agent_auth=False,query_files=True)
            toml=tomllib.loads((target/"case-001/task.toml").read_text())
            config=TaskConfig.model_validate(toml)
            self.assertEqual(config.agent.timeout_sec,300)
            self.assertIn({"source":"/tmp/memebench-native-tools.jsonl",
                           "destination":"agent/native-tools.jsonl","service":"main"},toml["artifacts"])
            # Trusted evaluator collection remains separate and unchanged.
            self.assertIn({"service":"mcp-server","command":"python tasks/_harbor/serve.py collect"},toml["verifier"]["collect"])
