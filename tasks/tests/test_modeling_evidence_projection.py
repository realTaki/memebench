"""No-model evaluator artifact tests: positive controls and restricted paths."""
from pathlib import Path
import tempfile
import unittest
from datetime import timedelta
from hashlib import sha256

import pyarrow.parquet as pq
from tasks.copy_trading_modeling.evidence_projection import (
    history_for_arm, initial_metadata, market_page, projection_sha256, validate_projection,
)
from tasks.copy_trading_modeling.history import CutoffHistory, HistoryCursorError
from tasks.copy_trading_zeroshot.mcp.evidence_projection import WITHHELD_RECEIPT
from tasks.tests.test_modeling_history import create_fixture, T
from tasks.tests.test_modeling_native import EvaluationFixture
from tasks.copy_trading_modeling.intake import Binding, Rejected
from tasks.copy_trading_modeling.seeded_roster import SeededRoster
from tasks.copy_trading_modeling.native_session import NativeModelingSession


class ModelingProjection(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=create_fixture(Path(self.tmp.name)/"shared")
        self.query=Path(self.tmp.name)/"query";self.query.mkdir()

    def history(self,arm):
        h=history_for_arm(self.root,T,arm=arm);self.addCleanup(h.close);return h

    def data(self,h,table,**kwargs):
        receipt=h.query_artifact(self.query,table,**kwargs)
        rows=pq.read_table(self.query/Path(receipt["path"]).name).to_pylist()
        return rows,receipt

    def test_full_is_existing_native_history_and_all_arms_preserve_raw_trading(self):
        full=self.history("full");self.assertIs(type(full),CutoffHistory)
        control,receipt=self.data(full,"trading",order="asc")
        self.assertEqual(len(control),2)  # prior only; no equal/future rows
        for arm in ("no-comments","no-name-symbol","no-derived-finance","no-basic-metadata"):
            h=self.history(arm);rows,proof=self.data(h,"trading",order="asc")
            self.assertEqual(rows,control)
            self.assertEqual((proof["count"],proof["history_cutoff"]),(receipt["count"],receipt["history_cutoff"]))
            h.advance_bound(T+timedelta(seconds=1),11)
            self.assertEqual(len(self.data(h,"trading",order="asc")[0]),3)

    def test_identity_is_masked_in_both_history_tables_and_initial_signal(self):
        for table,fields in (("tokens",("name","symbol")),("launches",("launch_name","launch_symbol"))):
            yes,_=self.data(self.history("full"),table,order="asc")
            no,_=self.data(self.history("no-name-symbol"),table,order="asc")
            self.assertTrue(any(r[fields[0]] is not None for r in yes))
            self.assertEqual(no,[{k:None if k in fields else v for k,v in row.items()} for row in yes])
        initial={"name":"C","symbol":"c","uri":"x","creator_address":"a","token_address":"c"}
        self.assertEqual(initial_metadata("no-name-symbol",initial),dict(initial,name=None,symbol=None))
        self.assertEqual(initial_metadata("full",initial),initial)

    def test_no_comments_withholds_entire_receipt_without_file(self):
        h=self.history("no-comments");before=set(self.query.iterdir())
        self.assertEqual(h.query_artifact(self.query,"replies",limit=1),WITHHELD_RECEIPT)
        self.assertEqual(set(self.query.iterdir()),before)
        self.assertEqual(len(self.data(self.history("full"),"replies")[0]),2)
        h.advance_bound(T+timedelta(seconds=1),11)
        self.assertEqual(h.query_artifact(self.query,"replies",limit=1),WITHHELD_RECEIPT)
        self.assertEqual(set(self.query.iterdir())-before,{x for x in self.query.iterdir() if x.name.endswith('.parquet')})

    def test_basic_launch_names_remain_without_timestamp_cursor_or_filter_oracle(self):
        h=self.history("no-basic-metadata");rows,page=self.data(h,"launches",limit=1,order="asc")
        self.assertEqual(page["count"],2);self.assertTrue(page["has_more"])
        self.assertIsNone(page["page_min_timestamp"]);self.assertIsNone(page["page_max_timestamp"])
        self.assertEqual(len(page["next_cursor"]),32);self.assertNotIn(":",page["next_cursor"])
        self.assertEqual(rows[0]["launch_name"],"old1")
        for field in ("launch_timestamp","launch_block_id","creator_address","launch_tx_id","graduated_time","graduation_tx_id"):
            self.assertIsNone(rows[0][field])
        rest,_=self.data(h,"launches",limit=1,order="asc",cursor=page["next_cursor"])
        self.assertNotEqual(rows[0]["token_address"],rest[0]["token_address"])
        before=set(self.query.iterdir())
        for table,kw in (("launches",{"wallet_address":"a"}),("launches",{"start":(T-timedelta(seconds=1)).isoformat()}),("launches",{"stop":T.isoformat()}),("tokens",{"wallet_address":"a"})):
            self.assertEqual(h.query_artifact(self.query,table,**kw),WITHHELD_RECEIPT)
        self.assertEqual(set(self.query.iterdir()),before)
        tokens,_=self.data(h,"tokens")
        self.assertTrue(any(r["name"] for r in tokens));self.assertTrue(all(r["update_authority"] is None and r["created_timestamp"] is None for r in tokens))
        h.advance_bound(T+timedelta(seconds=1),11)
        with self.assertRaises(HistoryCursorError):h.query_artifact(self.query,"launches",limit=1,order="asc",cursor=page["next_cursor"])
        self.assertEqual(initial_metadata("no-basic-metadata",{"name":"C","symbol":"c","uri":"x","creator_address":"a","token_address":"c"}),{"name":"C","symbol":"c","token_address":"c"})

    def test_actual_native_session_each_arm_fit_live_artifact_and_grade(self):
        bind=tuple(Binding(i,0,i-1,T+timedelta(seconds=i),100+i,i.to_bytes(16,"big")) for i in range(1,4))
        roster=SeededRoster(T,bind,sha256(b"fixture").hexdigest(),42,T-timedelta(days=7),T+timedelta(days=7))
        baseline=None
        for arm in ("full","no-name-symbol","no-comments","no-derived-finance","no-basic-metadata"):
            with self.subTest(arm=arm):
                work=Path(self.tmp.name)/arm;queries=work/"queries";evidence=work/"evidence"
                queries.mkdir(parents=True);evidence.mkdir()
                h=self.history(arm)
                run=NativeModelingSession(roster,h,EvaluationFixture(roster),evidence,queries,clock=lambda:1,
                       evidence_projection=arm,evidence_projection_sha256=projection_sha256())
                self.addCleanup(run.files.close)
                fit=run.dispatch("history_query",{"table":"trading","limit":100})
                self.assertEqual(fit["rows"],2)
                if arm=="no-comments":
                    before=set(queries.iterdir());self.assertEqual(run.dispatch("history_query",{"table":"replies"}),WITHHELD_RECEIPT)
                    self.assertEqual(set(queries.iterdir()),before)
                run.dispatch("seal_fit",{})
                for i in range(1,4):
                    signal=run.dispatch("current_signal",{})["signal"]
                    self.assertEqual(signal["ordinal"],i);self.assertEqual(signal["first_trade"],{"amount_usd":1.0})
                    if arm=="no-name-symbol":self.assertIsNone(signal["name"]);self.assertIsNone(signal["symbol"])
                    else:self.assertEqual(signal["name"],"old1")
                    if arm=="no-basic-metadata":self.assertNotIn("launch_timestamp",signal);self.assertNotIn("creator_address",signal)
                    else:self.assertIn("launch_timestamp",signal)
                    if arm=="no-derived-finance":
                        self.assertNotIn("trade_count",run.dispatch("token_market_summary",{})["rows"][0])
                        before=set(queries.iterdir());self.assertEqual(run.dispatch("token_ohlcv",{}),WITHHELD_RECEIPT);self.assertEqual(set(queries.iterdir()),before)
                    else:
                        self.assertEqual(run.dispatch("token_market_summary",{})["rows"][0]["trade_count"],1)
                        self.assertIn("path",run.dispatch("token_ohlcv",{}))
                    self.assertTrue(run.dispatch("submit_follow",{"ordinal":i,"follow":True})["accepted"])
                score=run.score();self.assertEqual(score["evidence_projection"],arm)
                self.assertEqual(score["evidence_projection_sha256"],projection_sha256())
                if baseline is None:baseline=score["metrics"]
                else:self.assertEqual(score["metrics"],baseline)

    def test_derived_finance_only_precomputed_market_values_masked(self):
        market={"rows":[{"token_address":"c","launch_timestamp":T.isoformat(),"trade_count":42}],"count":1,"next_offset":None}
        self.assertEqual(market_page("full","token_market_summary",market),market)
        actual=market_page("no-derived-finance","token_market_summary",market)
        self.assertNotIn("trade_count",actual["rows"][0]);self.assertEqual(actual["rows"][0]["token_address"],"c")
        self.assertEqual(market_page("no-derived-finance","token_ohlcv",{"rows":[],"count":0,"next_offset":None}),WITHHELD_RECEIPT)
        self.assertEqual(validate_projection("no-name-symbol",projection_sha256())[0],"no-name-symbol")
        with self.assertRaises(ValueError):validate_projection("no-name-symbol","1"*64)
