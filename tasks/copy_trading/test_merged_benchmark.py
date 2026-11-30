"""Regression tests for canonical merged task data and agent visibility."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from tasks.copy_trading.benchmark import Evaluation, SAMPLE_COLUMNS


class MergedTaskTests(unittest.TestCase):
    def test_one_file_supports_scopes_and_withholds_answers(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            task = root / "datasets" / "tasks" / "copy_trading"
            task.mkdir(parents=True)
            ids = [bytes.fromhex(f"{i:032x}") for i in (1, 2)]
            now = datetime(2025, 1, 1, tzinfo=timezone.utc)
            table = pa.table({
                "sample_id": pa.array(ids, type=pa.binary(16)),
                "token_address": ["a", "b"],
                "wallet_address": ["wallet-a", "wallet-b"],
                "first_buy_timestamp": [now, now],
                "first_buy_block_id": [101, 102],
                "first_trade": [{"quote_amount": 1.0}, {"quote_amount": 2.0}],
                "wallet_prior_tokens": pa.array([16, 16], type=pa.uint32()),
                "is_paper_sample": [True, False],
                "profitable": [False, True],
                "outcome": ["loss", "profit"],
                "net_swap_cashflow_usd": [-1.0, 1.0],
                "future_private_column": ["must not leak", "also private"],
            })
            pq.write_table(table, task / "copy_trading.parquet", row_group_size=1)
            ev = Evaluation.from_dataset(root)
            rows = ev.sample(2, seed=42)
            self.assertEqual({r["sample_id"] for r in rows}, {x.hex() for x in ids})
            for row in rows:
                self.assertEqual(set(row), set(SAMPLE_COLUMNS))
                self.assertEqual(ev.paper_membership(row["sample_id"]),
                                 row["sample_id"] == ids[0].hex())
                truth = row["sample_id"] == ids[1].hex()
                self.assertEqual(ev.verify(row["sample_id"], truth),
                                 {"correct": True, "real_label": truth})
            [paper] = ev.sample(1, seed=42, scope="paper")
            self.assertEqual(paper["sample_id"], ids[0].hex())

    def test_rejects_label_override_in_canonical_release(self):
        with TemporaryDirectory() as tmp:
            task = Path(tmp)
            (task / "copy_trading.parquet").touch()
            with self.assertRaisesRegex(ValueError, "only supported for legacy"):
                Evaluation(task, labels_path=task / "other.parquet")
