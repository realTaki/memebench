"""Regression tests for transfer-linked Bump Bot scores at a decision cutoff."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from tools.token_bump_evidence import _MIGRATOR, _SOL_MINT, token_bump_evidence


START = datetime(2025, 1, 1, tzinfo=timezone.utc)


def swap(wallet, block, quantity):
    buy = quantity > 0
    return dict(block_id=block, block_timestamp=START + timedelta(seconds=block),
                trader_address=wallet, tx_id=f"swap-{wallet}-{block}", log_index=0,
                input_token_address=_SOL_MINT if buy else "mint",
                output_token_address="mint" if buy else _SOL_MINT,
                input_amount=1 if buy else abs(quantity),
                output_amount=abs(quantity) if buy else 1)


def transfer(sender, receiver, block, signature=None):
    return dict(token_address="mint", from_address=sender, to_address=receiver,
                tx_id=signature or f"pay-{block}", transfer_index=0,
                block_id=block, block_timestamp=START + timedelta(seconds=block),
                token_amount_reported=100., transfer_id=f"transfer-{block}")


class BumpEvidenceTest(unittest.TestCase):
    def evaluate(self, swaps, transfers, *, before=100, before_block=100, graduation=None):
        launch = dict(token_address="mint", launch_block_id=1, launch_timestamp=START,
                      launch_tx_id="launch", creator_address="creator")
        if graduation is not None:
            launch.update(graduated_time=START + timedelta(seconds=graduation),
                          graduation_block_id=graduation)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name, rows in (("launches", [launch]), ("transfers", transfers)):
                dest = root / "datasets" / name
                dest.mkdir(parents=True)
                pq.write_table(pa.Table.from_pylist(rows), dest / f"{name}.parquet")
            table = pa.Table.from_pylist(swaps)
            def history(mint, cutoff):
                return table.filter(pc.less(table["block_timestamp"], cutoff))

            reader = SimpleNamespace(schema=table.schema, read_trading_history=history)
            result = token_bump_evidence(root, reader, "mint", START + timedelta(seconds=before),
                                         before_block=before_block)
        return result.to_pylist()[0]

    def test_paid_kol_via_intermediary_and_cutoffs(self):
        swaps = [swap("buyer", 2, 100), swap("kol", 5, -100)]
        links = [transfer("buyer", "relay", 3), transfer("relay", "kol", 4)]
        row = self.evaluate(swaps, links)
        self.assertEqual(row["highest_scored_group"], ["buyer", "relay", "kol"])
        self.assertEqual((row["highest_score_flip_count"], row["highest_score"]), (1, 1))
        self.assertIsNone(row["highest_scored_wallet"])
        self.assertFalse(row["matched"])
        for kwargs in (dict(before=8), dict(before_block=8), dict(graduation=8)):
            row = self.evaluate(swaps, [links[0], transfer("relay", "kol", 8)], **kwargs)
            self.assertEqual(row["scored_group_count"], 2)
            self.assertEqual(row["highest_score_flip_count"], 0)

    def test_swap_transfers_migrator_and_unequal_swaps(self):
        swaps = [swap("buyer", 2, 100), swap("kol", 4, -100)]
        links = [transfer("buyer", "kol", 2, "swap-buyer-2"),
                 transfer("buyer", _MIGRATOR, 3), transfer(_MIGRATOR, "kol", 4)]
        self.assertEqual(self.evaluate(swaps, links)["scored_group_count"], 2)
        row = self.evaluate([swaps[0], swap("kol", 4, -99)], [transfer("buyer", "kol", 3)])
        self.assertEqual((row["highest_score_flip_count"], row["highest_score_signed_net_quantity"]), (0, 1))

    def test_concatenates_member_histories_in_merge_order(self):
        # Global block order gives three flips. Upstream sequence +1,+1,-1,-1 gives one.
        swaps = [swap("A", 2, 1), swap("B", 3, -1), swap("A", 4, 1), swap("B", 5, -1)]
        row = self.evaluate(swaps, [transfer("A", "B", 6)])
        self.assertEqual(row["highest_score_flip_count"], 1)

    def test_uncertain_order_propagates_to_linked_group(self):
        swaps = [swap("A", 2, 1), swap("A", 2, -1), swap("B", 4, 1)]
        swaps[1]["tx_id"] = "separate-transaction"
        row = self.evaluate(swaps, [transfer("A", "B", 3)])
        self.assertIsNone(row["matched"])
        self.assertEqual(row["ambiguous_order_wallet_count"], 2)
        self.assertEqual(row["scored_group_count"], 0)

    def test_launch_bundle_links_and_strict_threshold(self):
        swaps = [swap("maker", 1, 1), swap("creator", 1, -1)]
        row = self.evaluate(swaps, [transfer("unrelated", "other", 6)])
        self.assertEqual(row["highest_scored_group"], ["maker", "creator"])
        self.assertEqual(row["highest_score"], 1)
        # Depositing the last sale at B makes the group boundary a flip for 51.
        for amounts, expected in [([1, -1] * 25 + [1, -2, 1], False),
                                  ([1, -1] * 26, True)]:
            swaps = [swap("B" if i == len(amounts) - 1 else "A", i + 2, q)
                     for i, q in enumerate(amounts)]
            row = self.evaluate(swaps, [transfer("A", "B", 50)])
            self.assertEqual(row["highest_score"], 51 if expected else 50)
            self.assertIs(row["matched"], expected)
