"""No-model checks for the evaluator/host source boundary."""
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from tasks.copy_trading_zeroshot.evaluation_identity import (
    PROMPT, SCORER, TASK, evaluator_identity, verify_configuration,
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


class EvaluationIdentityTest(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.git("init", "-q")
        self.config = "benchmarks/copy_trading_zeroshot/example/config.json"
        self.write(self.config, "{}")
        self.write(PROMPT, "fixed prompt\n")
        self.write(SCORER, "unchanged scorer\n")
        self.write(f"{TASK}/benchmark.py", "evaluation\n")
        self.write(f"{TASK}/mcp/_data/history.py", "point-in-time data\n")
        self.write(f"{TASK}/mcp/__main__.py", "retired standalone transport entry\n")
        self.write("tasks/_harbor/run.py", "host launch\n")
        self.write("tasks/copy_trading_modeling/history.py", "modeling evidence\n")
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "fixture")
        self.commit = self.git("rev-parse", "HEAD").decode().strip()
        self.meta = {
            "code_commit": self.commit,
            "configuration": {"path": self.config, "sha256": sha256(b"{}").hexdigest()},
            "system": {
                "evaluation_protocol": "local-query-artifact-native-direct-pnl-v4",
                "task_instruction_sha256": sha256(b"fixed prompt\n").hexdigest(),
            },
        }

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)

    def verify(self):
        verify_configuration(self.meta, require, root=self.root)

    def test_host_only_and_modeling_changes_do_not_invalidate_sealed_source(self):
        self.verify()
        expected = evaluator_identity(root=self.root, commit=self.commit)
        self.write("tasks/_harbor/run.py", "changed unrelated host launch\n")
        self.write("tasks/copy_trading_modeling/history.py", "changed modeling evidence\n")
        # The receipt still pins the profile from its actual run revision.
        self.write(self.config, '{"new_profile":true}')
        self.assertEqual(expected, evaluator_identity(root=self.root))
        self.verify()

    def test_retired_standalone_cli_is_not_part_of_runtime_identity(self):
        old_runtime = evaluator_identity(root=self.root, commit=self.commit)
        self.assertNotIn(f"{TASK}/mcp/__main__.py", old_runtime)
        (self.root / f"{TASK}/mcp/__main__.py").unlink()
        self.assertEqual(old_runtime, evaluator_identity(root=self.root))
        self.verify()
        # Actual runtime modules still fail when removed or changed.
        (self.root / f"{TASK}/mcp/_data/history.py").unlink()
        with self.assertRaisesRegex(ValueError, "history.py"):
            self.verify()

    def test_core_scoring_change_refused(self):
        self.write(SCORER, "modified scorer\n")
        with self.assertRaisesRegex(ValueError, "score_run.py"):
            self.verify()

    def test_evaluator_data_change_refused(self):
        self.write(f"{TASK}/mcp/_data/history.py", "future evidence\n")
        with self.assertRaisesRegex(ValueError, "history.py"):
            self.verify()

    def test_added_core_file_refused(self):
        self.write(f"{TASK}/mcp/new_evidence.py", "new source\n")
        with self.assertRaisesRegex(ValueError, "new_evidence.py"):
            self.verify()

    def test_removed_core_file_refused(self):
        (self.root / f"{TASK}/benchmark.py").unlink()
        with self.assertRaisesRegex(ValueError, "benchmark.py"):
            self.verify()

    def test_prompt_source_change_refused(self):
        self.write(PROMPT, "changed instruction\n")
        with self.assertRaisesRegex(ValueError, "instruction.md"):
            self.verify()

    def test_incorrect_receipt_prompt_refused(self):
        self.meta["system"]["task_instruction_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Task instruction hash"):
            self.verify()

    def test_missing_current_prompt_refused(self):
        del self.meta["system"]["task_instruction_sha256"]
        with self.assertRaisesRegex(ValueError, "Task instruction hash"):
            self.verify()

    def test_mismatched_profile_hash_refused(self):
        self.meta["configuration"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Configuration hash"):
            self.verify()
