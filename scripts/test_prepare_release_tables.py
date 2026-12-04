from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pyarrow as pa
import pyarrow.parquet as pq

from scripts import prepare_release_tables as m


class PrepareReleaseTablesTest(unittest.TestCase):
    def test_ties_span_multiple_input_chunks(self):
        raw = pa.table({
            "token_address": ["a"] * 7 + ["b"] * 2,
            "block_timestamp": [1] * 5 + [2] * 4,
            "transfer_id": list("edcbagfih"),
            "payload": list(range(9)),
        })
        with tempfile.TemporaryDirectory() as tmp, patch.object(m, "BATCH_SIZE", 3):
            root = Path(tmp)
            pq.write_table(raw, root / "input")
            result = m.stage_one(root / "input", root / "out", "transfers/test",
                                 ["token_address", "block_timestamp", "transfer_id"], (), 9)
            out = pq.read_table(root / "out")
            self.assertEqual(out["transfer_id"].to_pylist(), list("abcdefghi"))
            self.assertEqual(out["payload"].to_pylist(), [4, 3, 2, 1, 0, 6, 5, 8, 7])
            self.assertEqual(result["rows"], 9)
            self.assertTrue(pq.read_table(root / "input").equals(raw))

    def test_replies_keep_username_and_drop_profile_image(self):
        raw = pa.table({"token_address": ["a", "b"], "reply_timestamp": [1, 1],
                        "reply_id": [1, 2], "username": ["u", None],
                        "profile_image": ["unpublished fixture", None]})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pq.write_table(raw, root / "input")
            keys, drop, _ = m.RULES["replies/replies.parquet"]
            m.stage_one(root / "input", root / "out", "replies/test", keys, drop, 2)
            self.assertTrue(pq.read_table(root / "out").equals(raw.drop_columns(["profile_image"])))

    def test_rejects_inconsistent_cohort_flag(self):
        raw = pa.table({"launch_timestamp": [1], "token_address": ["a"],
                        "paper_sample_cohorts": [["pumpfun"]], "is_paper_sample": [False]})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pq.write_table(raw, root / "input")
            with self.assertRaisesRegex(ValueError, "not losslessly derivable"):
                m.stage_one(root / "input", root / "out", "launches/test",
                            ["launch_timestamp", "token_address"], ("is_paper_sample",), 1)
            self.assertFalse((root / "out").exists())


if __name__ == "__main__":
    unittest.main()
