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

from tasks import _download
from tasks.input_releases import ROOT, DATASET, TASK_DATASET, SHARED_FILES, SHARED_DIR, TASK_DIR, RECIPES


class DownloadTests(unittest.TestCase):
    def test_entrypoints_select_only_their_release(self):
        for script, handle, names, dest in (
            ("datasets/download_datasets.py", DATASET, SHARED_FILES, SHARED_DIR),
            ("tasks/download_tasks.py", TASK_DATASET, ("examples.parquet",), TASK_DIR),
        ):
            with patch.object(_download, "inventory", return_value=dict.fromkeys(names, 7)) as inventory:
                with patch.object(_download, "install") as install, patch.object(sys, "argv", [script, "--dry-run"]), redirect_stdout(io.StringIO()) as output:
                    runpy.run_path(str(ROOT / script), run_name="__main__")
                inventory.assert_called_once_with(handle + "/1")
                install.assert_not_called()
                for name in names:
                    self.assertIn(str(dest / name), output.getvalue())
                self.assertNotIn((TASK_DATASET if handle == DATASET else DATASET + "/1") + ":", output.getvalue())

    def test_inventory_cli_upgrade_notice_is_not_json(self):
        raw = ("Warning: Looks like you're using an outdated `kaggle` version (installed: 2.2.5)\n"
               '[{"name": "examples.parquet", "size": 4}]')
        with patch.object(_download, "cli", return_value=raw):
            self.assertEqual(_download.inventory(TASK_DATASET + "/1"), {"examples.parquet": 4})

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
            with patch.object(_download, "inventory", side_effect=fake_inventory), patch.object(_download.subprocess, "run", side_effect=fake_run) as run, redirect_stdout(io.StringIO()):
                a = _download.plan(DATASET + "/1", SHARED_FILES)
                b = _download.plan(TASK_DATASET + "/1", ("examples.parquet",))
                # Run either installer first. The other has an independent receipt.
                task = dest / "task"
                _download.install(b, task)
                self.assertFalse((dest / SHARED_FILES[0]).exists())
                _download.install(a, dest)
                self.assertEqual(run.call_count, len(SHARED_FILES) + 1)
                self.assertEqual((task / "examples.parquet").read_bytes(), payload)
                _download.install(a, dest)
                _download.install(b, task)
                self.assertEqual(run.call_count, len(SHARED_FILES) + 1)
                self.assertTrue((dest / _download.RECEIPT).is_file())
                self.assertTrue((task / _download.RECEIPT).is_file())

    def test_existing_file_without_receipt_is_not_replaced(self):
        with TemporaryDirectory() as d, patch.object(_download.subprocess, "run") as run, redirect_stdout(io.StringIO()):
            dest = Path(d)
            path = dest / "examples.parquet"
            path.write_bytes(b"keep")
            _download.install({"examples.parquet": (TASK_DATASET + "/1", "examples.parquet", 4)}, dest)
            self.assertEqual(path.read_bytes(), b"keep")
            with self.assertRaises(ValueError):
                _download.install({"examples.parquet": (TASK_DATASET + "/1", "examples.parquet", 5)}, dest)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
