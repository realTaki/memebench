"""Offline loader tests: run with python3 -m unittest test_download_datasets."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import download_datasets as dl


class DownloadTests(unittest.TestCase):
    def test_plan_rejects_legacy_or_ambiguous(self):
        for data in ({"datasets/trading/parts/part.parquet": 5},
                     {p + n: 9 for p in ("", "datasets/") for n in dl.REQUIRED}):
            with self.assertRaisesRegex(ValueError, "legacy, incomplete, or ambiguous"):
                dl.plan(data)

    def test_canonical_download_skips_retired_comment_bot_sidecars(self):
        for prefix in ("", "datasets/"):
            files = {prefix + name: 1 for name in dl.REQUIRED}
            for name in ("reply_labels_low", "coin_earliest_bot_low", "coin_earliest_bot_max"):
                files[prefix + "annotations/comment_bot/" + name + ".parquet"] = 1
            self.assertEqual(set(dl.plan(files)), set(dl.REQUIRED))

    def test_opt_in_recipes_requires_both_in_same_release_layout(self):
        for prefix in ("", "datasets/"):
            files = {prefix + name: 1 for name in dl.REQUIRED + dl.RECIPES}
            self.assertEqual(set(dl.plan(files)), set(dl.REQUIRED))
            plan = dl.plan(files, with_recipes=True)
            self.assertEqual(set(plan), set(dl.REQUIRED + dl.RECIPES))
            self.assertEqual(plan[dl.RECIPES[0]], (prefix + dl.RECIPES[0], 1))
            del files[prefix + dl.RECIPES[-1]]
            with self.assertRaisesRegex(ValueError, "missing the requested label recipes"):
                dl.plan(files, with_recipes=True)

    def test_paginated_manifest(self):
        pages = ['Next Page Token = cursor\n[{"name":"a","size":2}]',
                 '[{"name":"b","size":3}]']
        with patch.object(dl, "cli", side_effect=pages) as cli:
            self.assertEqual(dl.inventory("owner/name/5"), {"a": 2, "b": 3})
            self.assertEqual(cli.call_args.args[-2:], ("--page-token", "cursor"))

    def test_cli_install_and_rerun_preserves_recipe(self):
        for prefix in ("datasets/", ""):
            files = {prefix + n: len(n.encode()) for n in dl.REQUIRED}
            files[prefix + "replies/repro_responses.py"] = 200
            def metadata(*args):
                if args[0] == "status":
                    return '{"current_version_number":17}'
                self.assertEqual(args[1], dl.DATASET + "/17")
                return json.dumps([{"name": n, "size": s} for n, s in files.items()])
            def download(args, check):
                self.assertEqual(args[3], dl.DATASET + "/17")
                self.assertIn("--unzip", args)
                remote = args[args.index("-f") + 1]
                out = Path(args[args.index("-p") + 1]) / remote
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(remote.removeprefix(prefix).encode())
            with tempfile.TemporaryDirectory() as folder, patch.object(dl, "cli", side_effect=metadata), \
                    patch.object(dl.subprocess, "run", side_effect=download) as get, \
                    contextlib.redirect_stdout(io.StringIO()):
                dest = Path(folder) / "datasets"
                recipe = dest / "replies" / "repro_responses.py"
                recipe.parent.mkdir(parents=True)
                recipe.write_text("local trusted recipe")
                dl.main(["--dest", str(dest)])
                dl.main(["--version", "17", "--dest", str(dest)])
                self.assertEqual(get.call_count, len(dl.REQUIRED))
                self.assertEqual(recipe.read_text(), "local trusted recipe")
                for n in dl.REQUIRED:
                    self.assertEqual((dest / n).read_bytes(), n.encode())

    def test_dry_run_reports_install_space_without_writing(self):
        files = [{"name": name, "size": 100} for name in dl.REQUIRED]
        files[-1]["size"] = 250
        expected = 100 * (len(dl.REQUIRED) - 1) + 2 * 250
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, patch.object(dl, "cli", return_value=json.dumps(files)), \
                patch.object(dl.subprocess, "run") as get, contextlib.redirect_stdout(output):
            dest = Path(folder) / "datasets"
            dl.main(["--dry-run", "--version", "7", "--dest", str(dest)])
            self.assertFalse(dest.exists())
            get.assert_not_called()
        self.assertIn(f"Conservative free-space requirement: {expected:,} bytes", output.getvalue())

    def test_existing_data_and_symlinks_fail_before_transfer(self):
        items = dl.plan(dict.fromkeys(dl.REQUIRED, 10))
        with tempfile.TemporaryDirectory() as folder, patch.object(dl.subprocess, "run") as get:
            root = Path(folder) / "datasets"
            conflict = root / dl.REQUIRED[0]
            conflict.parent.mkdir(parents=True)
            conflict.write_text("existing")
            with self.assertRaisesRegex(ValueError, "already exists"):
                dl.install(dl.DATASET + "/7", items, root)
            self.assertEqual(conflict.read_text(), "existing")
            conflict.unlink()
            os.symlink(folder, root / "trading")
            with self.assertRaisesRegex(ValueError, "symlink"):
                dl.install(dl.DATASET + "/7", items, root)
            get.assert_not_called()

    def test_partial_download_keeps_live_tree_empty(self):
        items = dl.plan(dict.fromkeys(dl.REQUIRED, 10))
        with tempfile.TemporaryDirectory() as folder, patch.object(dl.subprocess, "run"), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "mismatch"):
                dl.install(dl.DATASET + "/7", items, Path(folder))
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
