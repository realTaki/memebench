"""Synthetic evaluator-side history and cursor contract; no real data/model calls."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
import struct

import pyarrow as pa
import pyarrow.parquet as pq

from tasks.copy_trading_modeling.history import CutoffHistory
from tasks.copy_trading_zeroshot.mcp._data.initial_token_metadata import initial_token_metadata
from tasks.copy_trading_zeroshot.mcp._data._history_layout import footer_fingerprint
from tasks.copy_trading_zeroshot.mcp._data._row_index_format import MAGIC, HEADER, layout

T = datetime(2025, 1, 1, tzinfo=timezone.utc)
STAMP = pa.timestamp("ms", tz="UTC")


def create_fixture(root, cutoff=T):
    """Small shared mount with per-table pre/equal/post records and future graduation."""
    root = Path(root)
    ts = [cutoff - timedelta(seconds=2), cutoff - timedelta(seconds=1),
          cutoff, cutoff + timedelta(seconds=1)]
    stamps = pa.array(ts, type=STAMP)
    blocks = [8, 9, 10, 11]
    fields = {
        "trading": {"block_timestamp": stamps, "block_id": blocks,
                    "trader_address": ["a", "b", "a", "a"],
                    "input_token_address": ["c", "other", "c", "c"],
                    "output_token_address": ["other", "c", "other", "other"],
                    "input_amount": [1., 2., 99., 100.], "ez_swaps_id": ["p1", "p2", "eq", "future"]},
        "transfers": {"block_timestamp": stamps, "block_id": blocks, "token_address": ["c"] * 4,
                      "from_address": ["a", "other", "a", "a"], "to_address": ["other", "a", "a", "a"],
                      "transfer_id": ["p1", "p2", "eq", "future"]},
        "launches": {"launch_timestamp": stamps, "launch_block_id": blocks, "token_address": ["c", "d", "e", "f"],
                     "creator_address": ["a"] * 4, "launch_tx_id": ["p1", "p2", "eq", "future"],
                     "graduated_time": pa.array([ts[1], ts[3], ts[2], ts[3]], type=STAMP),
                     "graduation_block_id": [9, 11, 10, 11],
                     "graduation_tx_id": ["known", "hidden", "eq", "future"],
                     "graduation_sol_amount_raw": [11, 22, 33, 44],
                     "paper_sample_cohorts": ["future_cohort"] * 4},
        "replies": {"reply_timestamp": stamps, "reply_id": ["p1", "p2", "eq", "future"],
                    "token_address": ["c"] * 4, "user_address": ["a"] * 4,
                    "text": ["old1", "old2", "eq", "future"], "total_likes": [1, 2, 99, 100],
                    "is_bot_comment_response": [False, True, False, True]},
        "tokens": {"fetched_timestamp": stamps, "created_timestamp": pa.array([ts[0]] * 4, type=STAMP),
                   "token_address": ["c", "d", "d", "f"], "name": ["old1", "old2", "issued d", "future"],
                   "symbol": ["C", "D?", "D", "F"], "identity_source": ["launch_tx", "other", "launch_tx", "launch_tx"],
                   "identity_launch_tx_id": ["p1", None, "p2", "future"], "identity_same_slot_later_tx_ids": [[],[],[],["proved-after-create"]], "update_authority": ["a"] * 4},
    }
    for name, cols in fields.items():
        path = root / name
        path.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.table(cols), path / (name + ".parquet"), row_group_size=3)
    # Use the *same* immutable binary postings format as the release, without
    # relying on a data clone: key -> exact physical row positions.
    for name, index in (("coin", {"c": [0,1,2,3], "other": [0,1,2,3]}),
                        ("trader", {"a":[0,2,3], "b":[1]})):
        keys = sorted(index)
        width = 12
        offsets = [0]
        for key in keys:
            offsets.append(offsets[-1] + len(index[key]))
        namestart, offstart, rowstart, length = layout(width, len(keys), offsets[-1])
        fp = bytes.fromhex(footer_fingerprint(root/"trading/trading.parquet"))
        b = bytearray(length)
        HEADER.pack_into(b, 0, MAGIC, 1, width, 4, len(keys), offsets[-1], fp)
        for i,key in enumerate(keys):
            b[namestart+i*width:namestart+(i+1)*width] = key.encode().ljust(width,b"\0")
        struct.pack_into("<"+"Q"*len(offsets), b, offstart, *offsets)
        struct.pack_into("<"+"I"*offsets[-1], b, rowstart, *(row for key in keys for row in index[key]))
        (root/"trading"/(name+".index")).write_bytes(b)
    return root


class ModelingHistory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = create_fixture(Path(self.tmp.name) / "shared")
        self.history = CutoffHistory(self.root, T)
        self.artifacts = Path(self.tmp.name) / "query"
        self.artifacts.mkdir()

    def tearDown(self):
        self.history.close()
        self.tmp.cleanup()

    def test_advance_reuses_reader_and_enforces_block_and_time(self):
        first,_=self.history.query('trading',token_address='c',order='asc')
        reader=self.history._files['trading']
        postings=self.history._postings['coin']
        self.assertEqual(first.num_rows,2)
        self.history.advance_bound(T+timedelta(seconds=2),11)
        later,_=self.history.query('trading',token_address='c',order='asc')
        self.assertIs(self.history._files['trading'],reader)
        self.assertIs(self.history._postings['coin'],postings)
        self.assertEqual(later['ez_swaps_id'].to_pylist(),['p1','p2','eq'])
        launches,_=self.history.query('launches',columns=['launch_tx_id','graduation_tx_id'],order='asc')
        self.assertEqual(launches['launch_tx_id'].to_pylist(),['p1','p2','eq'])
        self.assertEqual(launches['graduation_tx_id'].to_pylist(),['known',None,'eq'])
        comments,_=self.history.query('replies',columns=['reply_id'],order='asc')
        self.assertEqual(comments['reply_id'].to_pylist(),['p1','p2','eq','future'])
        self.history.advance_bound(T+timedelta(seconds=2),12)  # same timestamp, next block
        later,_=self.history.query('trading',token_address='c',order='asc')
        self.assertEqual(later.num_rows,4)
        with self.assertRaises(ValueError):self.history.advance_bound(T+timedelta(seconds=2),11)

    def test_all_modalities_strict_before_cut_and_grad_event_mask(self):
        catalog = self.history.tables()
        self.assertEqual({x["table"] for x in catalog["tables"]},
                         {"trading", "transfers", "launches", "replies", "tokens"})
        for table in catalog["tables"]:
            name = table["table"]
            page, cursor = self.history.query(name,order="asc")
            self.assertEqual(page.num_rows, 2, name)
            self.assertIsNone(cursor)
            self.assertTrue(all(t < T for t in page[table["time_column"]].to_pylist()))
        launches, _ = self.history.query("launches", order="asc", columns=["graduation_tx_id", "graduated_time",
                                                               "graduation_sol_amount_raw"])
        self.assertEqual(launches["graduation_tx_id"].to_pylist(), ["known", None])
        self.assertEqual(launches["graduation_sol_amount_raw"].to_pylist(), [11, None])
        self.assertIsNone(launches["graduated_time"][1].as_py())
        self.assertNotIn("paper_sample_cohorts", self.history.query("launches")[0].column_names)
        launches, _ = self.history.query("launches", order="asc", columns=["launch_name", "launch_symbol"])
        # Token d's snapshot is dated exactly T (excluded from tokens query), but
        # its certified issuance identity is attached to exact pre-cut launch p2.
        self.assertEqual(launches["launch_name"].to_pylist(), ["old1", "issued d"])
        self.assertEqual(launches["launch_symbol"].to_pylist(), ["C", "D"])
        snapshots, _ = self.history.query("tokens", order="asc", columns=["name"])
        self.assertEqual(snapshots["name"].to_pylist(), ["old1", "old2"])
        self.assertNotIn("total_likes", self.history.query("replies")[0].column_names)
        for table, cols in (("examples", None), ("replies", ["total_likes"]),
                            ("launches", ["paper_sample_cohorts"])):
            with self.assertRaises(ValueError):
                self.history.query(table, columns=cols)

    def test_unlimited_pages_filtered_cursor_no_duplicates_and_precise_timestamp(self):
        # Mixed input/output token match, no role-bound identities, repeatable pages.
        page, cur = self.history.query("trading", token_address="c", columns=["ez_swaps_id"], limit=1,order="asc")
        self.assertEqual(page.to_pylist(), [{"ez_swaps_id": "p1"}])
        self.assertEqual(self.history.query("trading", token_address="c", columns=["ez_swaps_id"], limit=1,order="asc")[0],
                         page)
        values = page["ez_swaps_id"].to_pylist()
        while cur is not None:
            page, cur = self.history.query("trading", cursor=cur, token_address="c",
                                           columns=["ez_swaps_id"], limit=1,order="asc")
            values.extend(page["ez_swaps_id"].to_pylist())
        self.assertEqual(values, ["p1", "p2"])
        # Intersect independent wallet and coin filters, leveraging trader postings.
        page, _ = self.history.query("trading", token_address="c", wallet_address="b", columns=["ez_swaps_id"])
        self.assertEqual(page["ez_swaps_id"].to_pylist(), ["p2"])
        self.assertEqual(set(self.history._postings), {"coin", "trader"})
        transfers, _ = self.history.query("transfers", wallet_address="a", columns=["transfer_id"],order="asc")
        self.assertEqual(transfers["transfer_id"].to_pylist(), ["p1", "p2"])
        # A finer-grained cutoff than the stored ms timestamp still includes that event.
        with CutoffHistory(self.root, T + timedelta(microseconds=1)) as finer:
            page, _ = finer.query("trading", columns=["ez_swaps_id"],order="asc")
            self.assertEqual(page["ez_swaps_id"].to_pylist(), ["p1", "p2", "eq"])
        narrow, _ = self.history.query("trading", start=T-timedelta(seconds=1),
                                      stop=T, columns=["ez_swaps_id"])
        self.assertEqual(narrow["ez_swaps_id"].to_pylist(), ["p2"])

    def test_signal_identity_matches_attested_prior_launch_only(self):
        def at(token, when=T, block=10, trigger_tx=None):
            return initial_token_metadata(self.root,token,when,before_block=block,trigger_tx=trigger_tx)
        c=at("c");self.assertEqual((c["name"],c["symbol"]),("old1","C"))
        self.assertEqual(c["creator_address"],"a")
        self.assertEqual(c["launch_block_id"],8)
        self.assertEqual(c["launch_timestamp"],(T-timedelta(seconds=2)).isoformat())
        self.assertIsNone(c["description"]);self.assertNotIn("graduated_time",c)
        self.assertEqual((at("d")["name"],at("d")["symbol"]),("issued d","D"))
        for tok in ("unknown","e","f"):
            self.assertIsNone(at(tok)["name"]);self.assertIsNone(at(tok)["symbol"])
        self.assertEqual(at("f",T+timedelta(seconds=1),12)["name"],"future") # earlier block at equal timestamp
        self.assertIsNone(at("f",T+timedelta(seconds=2),11)["name"]) # same block, no order proof
        self.assertIsNone(at("f",T+timedelta(seconds=1),11,"future")["name"]) # creation tx itself
        self.assertIsNone(at("f",T+timedelta(seconds=1),11,"not-proved")["name"])
        self.assertIsNone(at("f",T,11,"proved-after-create")["name"]) # later timestamp never qualifies
        self.assertEqual(at("f",T+timedelta(seconds=1),11,"proved-after-create")["name"],"future")
        self.assertEqual(at("f",T+timedelta(seconds=2),12)["name"],"future")
        self.assertIsNone(at("e",T+timedelta(seconds=2),12)["name"]) # no matching attested launch tx

    def test_supplement_requires_exact_launch_and_order(self):
        from unittest.mock import patch
        pack={("e","eq"):{"token_address":"e","launch_tx_id":"eq","launch_block_id":10,
              "name":"proved issuance","symbol":"E","uri":"ipfs://fixture","identity_same_slot_later_tx_ids":["later"]}}
        with patch("tasks.copy_trading_zeroshot.mcp._data.initial_token_metadata._supplement",return_value=pack):
            self.assertIsNone(initial_token_metadata(self.root,"e",T,before_block=10)["name"])
            self.assertIsNone(initial_token_metadata(self.root,"e",T,before_block=10,trigger_tx="unknown")["name"])
            direct=initial_token_metadata(self.root,"e",T,before_block=10,trigger_tx="later")
            self.assertEqual((direct["name"],direct["symbol"],direct["uri"]),("proved issuance","E","ipfs://fixture"))
            self.assertIsNone(initial_token_metadata(self.root,"c",T-timedelta(seconds=3),before_block=10)["name"])
            self.assertEqual(initial_token_metadata(self.root,"e",T+timedelta(seconds=1),before_block=11)["name"],"proved issuance")
            pack[("e","eq")]["launch_block_id"]=11
            self.assertIsNone(initial_token_metadata(self.root,"e",T+timedelta(seconds=1),before_block=11)["name"])

    def test_ordered_pagination_count_frontier_and_unordered_tables(self):
        import pyarrow.compute as pc
        # Reverse physical placement across row groups and tie two timestamps.
        f=self.root/"replies/replies.parquet"
        original=pq.read_table(f)
        shuffled=original.take(pa.array([1,3,0,2],type=pa.int64()))
        pq.write_table(shuffled,f,row_group_size=2)
        self.history.advance_bound(T+timedelta(seconds=2),12)
        for table,col,asc in (("trading","ez_swaps_id",["p1","p2","eq","future"]),
                              ("replies","reply_id",["p1","p2","eq","future"])):
            for order in ("asc","desc"):
                values=[];cursor=None
                expected=asc if order=="asc" else asc[::-1]
                while True:
                    receipt=self.history.query_artifact(self.artifacts,table,columns=[col],limit=3,cursor=cursor,order=order)
                    page=pq.read_table(self.artifacts/Path(receipt["path"]).name)
                    values+=page[col].to_pylist()
                    self.assertEqual(receipt["count"],4)
                    self.assertEqual(receipt["rows"],len(page))
                    self.assertEqual(receipt["order"],order)
                    self.assertIsNotNone(receipt["page_min_timestamp"])
                    self.assertEqual(receipt["has_more"],receipt["next_cursor"] is not None)
                    cursor=receipt["next_cursor"]
                    if cursor is None:break
                self.assertEqual(values,expected)
        first=self.history.query_artifact(self.artifacts,"trading",limit=1,token_address="c")
        self.assertEqual(first["order"],"desc")
        self.assertEqual(first["count"],4)
        self.assertEqual(first["page_min_timestamp"],(T+timedelta(seconds=1)).isoformat())
        cursor=first["next_cursor"]
        for changes in ({"token_address":"other"},{"order":"asc"},{"columns":["block_timestamp"]}):
            args={"token_address":"c",**changes}
            with self.assertRaises(ValueError):self.history.query("trading",cursor=cursor,**args)
        # Even a new ordinal with the exact same time/block invalidates old cursor.
        self.history.advance_bound(T+timedelta(seconds=2),12)
        with self.assertRaises(ValueError):self.history.query("trading",cursor=cursor,token_address="c")
        empty=self.history.query_artifact(self.artifacts,"trading",token_address="unknown")
        self.assertEqual((empty["rows"],empty["count"],empty["has_more"],empty["next_cursor"],empty["page_min_timestamp"],empty["page_max_timestamp"]),(0,0,False,None,None,None))

    def test_optional_block_boundary_and_streamed_parquet(self):
        with CutoffHistory(self.root, T, before_block=9) as strict:
            page, _ = strict.query("trading", columns=["ez_swaps_id"])
            self.assertEqual(page["ez_swaps_id"].to_pylist(), ["p1"])
            launches, _ = strict.query("launches", columns=["graduation_tx_id"])
            self.assertEqual(launches["graduation_tx_id"].to_pylist(), [None])
        receipt = self.history.query_artifact(self.artifacts, "trading", columns=["ez_swaps_id"], limit=1,order="asc")
        self.assertEqual(receipt["format"], "parquet")
        self.assertEqual(receipt["cutoff"],T.isoformat())
        self.assertEqual(receipt["history_cutoff"],T.isoformat())
        self.assertIsNone(receipt["history_before_block"])
        self.assertEqual(receipt["rows"], 1)
        self.assertIsNotNone(receipt["next_cursor"])
        path = self.artifacts / Path(receipt["path"]).name
        self.assertEqual(pq.read_table(path)["ez_swaps_id"].to_pylist(), ["p1"])
        self.assertEqual(path.stat().st_size, receipt["bytes"])
        self.assertEqual(len(list(self.artifacts.iterdir())), 1)
        self.assertEqual(receipt["columns"], ["ez_swaps_id"])


if __name__ == "__main__":
    unittest.main()
