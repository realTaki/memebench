"""No-network contract checks for independent dataset/task downloads."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tasks import input_releases
from tasks.input_releases import ROOT, DATASET, TASK_DATASET, SHARED_FILES, SHARED_DIR, TASK_DIR, RECIPES


class DownloadTests(unittest.TestCase):
    def test_entrypoints_select_only_their_release(self):
        for script, handle, names, dest in (
            ("datasets/download_datasets.py", DATASET, SHARED_FILES, SHARED_DIR),
            ("tasks/download_tasks.py", TASK_DATASET, ("examples.parquet",), TASK_DIR),
        ):
            with patch.object(input_releases, "inventory", return_value=dict.fromkeys(names, 7)) as inventory:
                with patch.object(input_releases, "install") as install, patch.object(sys, "argv", [script, "--dry-run"]), redirect_stdout(io.StringIO()) as output:
                    runpy.run_path(str(ROOT / script), run_name="__main__")
                inventory.assert_called_once_with(handle + "/1")
                install.assert_not_called()
                for name in names:
                    self.assertIn(str(dest / name), output.getvalue())
                self.assertNotIn((TASK_DATASET if handle == DATASET else DATASET + "/1") + ":", output.getvalue())

    def test_inventory_cli_upgrade_notice_is_not_json(self):
        raw = ("Warning: Looks like you're using an outdated `kaggle` version (installed: 2.2.5)\n"
               '[{"name": "examples.parquet", "size": 4}]')
        with patch.object(input_releases, "cli", return_value=raw):
            self.assertEqual(input_releases.inventory(TASK_DATASET + "/1"), {"examples.parquet": 4})

    def test_install_is_independent_and_idempotent(self):
        payload = b"fixture"
        with TemporaryDirectory() as d:
            dest = Path(d)
            def fake_inventory(handle):
                return dict.fromkeys((*SHARED_FILES, *RECIPES) if handle.startswith(DATASET + "/") else ("examples.parquet",), len(payload))
            def fake_run(args, **kwargs):
                target = Path(args[args.index("-p") + 1]) / args[args.index("-f") + 1]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(payload)
                return subprocess.CompletedProcess(args, 0)
            with patch.object(input_releases, "inventory", side_effect=fake_inventory), patch.object(input_releases.subprocess, "run", side_effect=fake_run) as run, redirect_stdout(io.StringIO()):
                a = input_releases.plan(DATASET + "/1", SHARED_FILES)
                b = input_releases.plan(TASK_DATASET + "/1", ("examples.parquet",))
                # Run either installer first. The other has an independent receipt.
                task = dest / "task"
                input_releases.install(b, task)
                self.assertFalse((dest / SHARED_FILES[0]).exists())
                input_releases.install(a, dest)
                self.assertEqual(run.call_count, len(SHARED_FILES) + 1)
                self.assertEqual((task / "examples.parquet").read_bytes(), payload)
                input_releases.install(a, dest)
                input_releases.install(b, task)
                self.assertEqual(run.call_count, len(SHARED_FILES) + 1)
                self.assertTrue((dest / input_releases.RECEIPT).is_file())
                self.assertTrue((task / input_releases.RECEIPT).is_file())

    def test_existing_file_without_receipt_is_not_replaced(self):
        with TemporaryDirectory() as d, patch.object(input_releases.subprocess, "run") as run, redirect_stdout(io.StringIO()):
            dest = Path(d)
            path = dest / "examples.parquet"
            path.write_bytes(b"keep")
            input_releases.install({"examples.parquet": (TASK_DATASET + "/1", "examples.parquet", 4)}, dest)
            self.assertEqual(path.read_bytes(), b"keep")
            with self.assertRaises(ValueError):
                input_releases.install({"examples.parquet": (TASK_DATASET + "/1", "examples.parquet", 5)}, dest)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
