import tempfile
import unittest
from pathlib import Path

import pandas as pd

from scripts import freeze_author_paper_rows as m


class AuthorRowsTest(unittest.TestCase):
    def records(self):
        return pd.DataFrame([
            dict(trader_address=f"wallet-{i}", token_address="mint", date=f"2025-01-{i:02}",
                 first_txn_date=f"2025-01-{i:02}", num_trades=16,
                 label=(-1, 0, 1)[i % 3], unrelated_feature=1 if i < 11 else None)
            for i in range(1, 12)
        ])

    def test_drop_full_row_label_and_time_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            source = p / "author.csv"
            self.records().to_csv(source, index=False)
            result = m.freeze(source, m.sha(source), p / "out",
                              source_reference="synthetic fixture", source_kind="author-artifact")
            self.assertEqual(result["complete_case_count"], 10)
            self.assertEqual(result["splits"], {"test": 2, "train": 7, "validation": 1})
            x = pd.read_parquet(p / "out/membership.parquet")
            y = pd.read_parquet(p / "out/evaluator_labels.parquet")
            self.assertNotIn("profitable", x)
            self.assertEqual(set(x["paper_split"]), {"train", "validation", "test"})
            self.assertEqual(y["profitable"].to_list(), [False, True, False, False, True, False,
                                                         False, True, False, False])

    def test_wrong_history_and_duplicate_identity_rejected(self):
        x = self.records()
        x.loc[0, "num_trades"] = 15
        with self.assertRaisesRegex(ValueError, ">15 history"):
            m.normalize(x)
        x.loc[0, "num_trades"] = 16
        with self.assertRaisesRegex(ValueError, "duplicate"):
            m.normalize(pd.concat([x, x.head(1)]))
