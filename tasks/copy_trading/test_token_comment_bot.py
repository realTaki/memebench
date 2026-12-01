"""Point-in-time bot counts for embedded and older sparse-label releases."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from tools import token_comment_bot, token_replies

CUT = "1970-01-01T00:00:00.100Z"
TS = pa.timestamp("ms", tz="UTC")


class CommentBotTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.replies = self.root / "datasets/replies/replies.parquet"
        self.replies.parent.mkdir(parents=True)
        self.sidecar = self.root / "datasets/annotations/comment_bot/reply_labels_low.parquet"

    def put(self, items, embedded=True, dtype=None):
        # Intentionally duplicate text/author, never IDs.
        coins, ticks, labels = zip(*items)
        data = {"token_address": coins, "reply_timestamp": pa.array(ticks, type=TS),
                "reply_id": list(range(len(coins))), "text": ["same"] * len(coins),
                "user_address": ["u"] * len(coins)}
        if embedded:
            data["is_bot_comment"] = pa.array(labels, type=dtype or pa.bool_())
        pq.write_table(pa.table(data), self.replies)

    def get(self, coin="A", t=CUT):
        return token_comment_bot(self.root, coin, t).to_pylist()[0]

    def test_enriched_counts_and_strict_cutoff(self):
        self.put([("A", i, True) for i in range(101)] + [("A", None, True), ("B", 0, True)])
        self.sidecar.parent.mkdir(parents=True)
        self.sidecar.write_bytes(b"must not be used")
        self.assertEqual(self.get(), dict(matched=True, bot_comment_count=100,
                         visible_reply_count=100, annotated_reply_count=100, unknown_reply_count=0))
        self.assertEqual(self.get(t="1970-01-01T00:00:00.002Z")["matched"], False)
        self.assertEqual(self.get(t="1970-01-01T00:00:00.002001Z")["matched"], True)
        self.assertEqual(self.get("B")["bot_comment_count"], 1)
        self.assertEqual(self.get("C")["matched"], False)
        self.assertNotIn("is_bot_comment", token_replies(self.root, "A", CUT).column_names)

    def test_dual_label_source_is_explicit_and_strict(self):
        self.put([("A", i, False) for i in range(4)])
        old = pq.read_table(self.replies)
        old = old.append_column("is_bot_comment_response", pa.array([False, True, True, False]))
        old = old.append_column("is_bot_comment_decision", pa.array([True, True, True, None], type=pa.bool_()))
        old = old.append_column("bot_probability_decision", pa.array([.8, .9, .5, None], type=pa.float64()))
        pq.write_table(old, self.replies)
        self.assertEqual(self.get()["bot_comment_count"], 2)
        before = token_comment_bot(self.root, "A", "1970-01-01T00:00:00.002Z", label_source="decision").to_pylist()[0]
        after = token_comment_bot(self.root, "A", CUT, label_source="decision").to_pylist()[0]
        self.assertEqual(before["bot_comment_count"], 2)
        self.assertEqual(after["bot_comment_count"], 3)
        self.assertEqual(after["unknown_reply_count"], 1)
        self.assertTrue(after["matched"])

    def test_null_bounds(self):
        for values, matched in [
            ([None, None], False), ([True, False, None], False),
            ([False, False, False], False), ([True, True, None], None),
            ([True, True, True, None], True), ([None, None, None], None),
        ]:
            with self.subTest(values=values):
                self.put([("A", 1, flag) for flag in values])
                result = self.get()
                self.assertIs(result["matched"], matched)
                self.assertEqual(result["bot_comment_count"], values.count(True))
                self.assertEqual(result["unknown_reply_count"], values.count(None))

    def test_legacy_never_assumes_unlabelled_or_edited_are_negative(self):
        self.put([("A", i, False) for i in range(5)], embedded=False)
        self.assertIsNone(self.get()["matched"])
        self.sidecar.parent.mkdir(parents=True)
        pq.write_table(pa.table({
            "token_address": ["A"] * 4, "reply_id": [0, 1, 2, 3],
            "reply_timestamp": pa.array([0, 1, 2, 3], type=TS),
            "bot": [True, True, False, True],
            "text_sha256": [sha256(b"same").digest()] * 3 + [sha256(b"changed").digest()],
        }), self.sidecar)
        self.assertEqual(self.get(), dict(matched=None, bot_comment_count=2,
                         visible_reply_count=5, annotated_reply_count=3, unknown_reply_count=2))
        self.put([("A", i, None) for i in range(5)])
        self.assertEqual(self.get()["annotated_reply_count"], 0)

    def test_reject_non_boolean(self):
        self.put([("A", 1, 1)], dtype=pa.int8())
        with self.assertRaisesRegex(ValueError, "Boolean"):
            self.get()


if __name__ == "__main__":
    unittest.main()
