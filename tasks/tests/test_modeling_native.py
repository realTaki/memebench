"""Seeded real task roster and native shared-session contract on invented rows."""
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from tasks.copy_trading_modeling.intake import Binding, Rejected
from tasks.copy_trading_modeling.seeded_roster import SeededRoster, select, live_seconds, ticks
from tasks.copy_trading_modeling.native_session import NativeModelingSession, NS
from tasks.copy_trading_modeling.native_mcp import validate
from tasks.copy_trading_modeling.history import CutoffHistory
from tasks.tests.test_modeling_history import create_fixture

UTC=timezone.utc
T=datetime(2024,10,1,tzinfo=UTC)


class EvaluationFixture:
    def __init__(self,roster):
        self.issued={};self.bind={b.sample_id.hex():b for b in roster.bindings};self.x=self
        self.table=pa.Table.from_pylist([{"sample_id":b.sample_id,"gross_buy_cost_usd":1.,"gross_sell_proceeds_usd":2.,
                "net_swap_cashflow_usd":1.,"first_trade":{"amount_usd":1.},"replay_status":"reconciled"} for b in roster.bindings])
    def issue_direct(self,g,o,sid):
        b=self.bind[sid];assert (g,o)==(b.row_group,b.offset)
        row={"sample_id":sid,"token_address":"c","wallet_address":"a","first_buy_timestamp":b.time.isoformat(),
             "first_buy_block_id":b.block,"first_trade":{"amount_usd":1.,"label":"hidden"},"future_label":True}
        self.issued[sid]=(g,o,row);return row
    def has_context_tools(self):return True
    def _context(self,sid,name):
        assert sid in self.issued
        self.market_sid=sid
        return pa.Table.from_pylist([{"trade_count":1}]) if name=="token_market_summary" else pa.Table.from_pylist([{"open":1.0,"close":2.0}])
    def read_row_group(self,g,columns):return self.table.select(columns)


class SeededModeling(unittest.TestCase):
    def setUp(self):self.d=tempfile.TemporaryDirectory(); self.root=Path(self.d.name)
    def tearDown(self):self.d.cleanup()

    def test_seed_time_split_and_stable_distinct_order(self):
        # Deliberately non-uniform timestamp distribution, same time and block
        # ties, and an ineligible late record must not distort the eligible span.
        offsets=[0,1,2,3,4,75,80,85,90,90,90,95,96,100,1000]
        data=pa.table({"sample_id":pa.array([i.to_bytes(16,"big") for i in range(len(offsets))],pa.binary(16)),
          "first_buy_timestamp":pa.array([T+timedelta(seconds=s) for s in offsets],pa.timestamp("ms",tz="UTC")),
          "first_buy_block_id":pa.array([s for s in offsets],pa.int64()),
          "wallet_prior_tokens":pa.array([16]*(len(offsets)-1)+[0],pa.uint32()),"is_paper_sample":pa.array([True]*8+[False]+[True]*(len(offsets)-9))})
        p=self.root/'sample.parquet';pq.write_table(data,p,row_group_size=4)
        with pq.ParquetFile(p) as f:
            a=select(f,42,3);b=select(f,42,3);c=select(f,43,2);all_rows=select(f,42,3,False)
            self.assertEqual(a,b);self.assertEqual(a[2],all_rows[2]);self.assertNotEqual(a[2],c[2]);self.assertEqual((a[0],a[1]),(T,T+timedelta(seconds=100)))
            self.assertTrue(T+timedelta(seconds=25)<=a[2]<=T+timedelta(seconds=75))
            self.assertEqual(len(a[5]),3);self.assertEqual(len({s.sample_id for s in a[5]}),3)
            self.assertTrue(all(s.time>a[2] for s in a[5]));self.assertEqual(list(a[5]),sorted(a[5],key=lambda s:(s.time,s.block,s.sample_id)))
            with self.assertRaises(Rejected):select(f,42,0)
            with self.assertRaises(Rejected):select(f,42,100)
        self.assertEqual(live_seconds(200),6000);self.assertEqual(live_seconds(3),90)
    def make_session(self,clock):
        b=tuple(Binding(i,0,i-1,T+timedelta(seconds=i),100+i,i.to_bytes(16,'big')) for i in range(1,4))
        roster=SeededRoster(T,b,sha256(b'fixture').hexdigest(),42,T-timedelta(days=7),T+timedelta(days=7))
        h=CutoffHistory(create_fixture(self.root/'data',T),T)
        q=self.root/'query';q.mkdir(); e=self.root/'evidence';e.mkdir()
        return NativeModelingSession(roster,h,EvaluationFixture(roster),e,q,clock=clock)
    def test_shared_session_history_and_order(self):
        time=[0];r=self.make_session(lambda:time[0]);self.addCleanup(r.files.close);self.addCleanup(r.history.close)
        self.assertEqual(r.dispatch('session_status',{})['phase'],'fit')
        self.assertIsNone(r.dispatch('session_status',{})['fit_transition'])
        with self.assertRaises(Rejected):r.dispatch('current_signal',{})
        page=r.dispatch('history_query',{'table':'trading','limit':1});self.assertEqual(page['rows'],1)
        time[0]=100*NS;sealed=r.dispatch('seal_fit',{});self.assertEqual(r.live_end,190*NS)
        self.assertEqual(sealed['fit_transition'],'sealed')
        self.assertEqual(r.dispatch('history_query',{'table':'trading','limit':1,'cursor':page['next_cursor']})['rows'],1)
        for i in range(1,4):
            sig=r.dispatch('current_signal',{});self.assertEqual(sig,r.dispatch('current_signal',{}));self.assertEqual(sig['signal']['ordinal'],i)
            self.assertNotIn('label',sig['signal']['first_trade']);self.assertNotIn('sample_id',sig['signal'])
            self.assertEqual((sig['signal']['name'],sig['signal']['symbol']),('old1','C'))
            with self.assertRaises(Rejected):r.dispatch('submit_follow',{'ordinal':i+1,'follow':False})
            self.assertEqual(r.dispatch('submit_follow',{'ordinal':i,'follow':True})['submitted'],i)
        self.assertEqual(r.score()['metrics']['scored_cases'],3)
        self.assertEqual(r.dispatch('session_status',{})['phase'],'complete')
        with self.assertRaises(Rejected):r.dispatch('current_signal',{})
    def test_live_history_advances_only_after_actual_signal_issuance(self):
        time=[0];r=self.make_session(lambda:time[0]);self.addCleanup(r.files.close);self.addCleanup(r.history.close)
        def observed(table='trading',**args):
            page=r.dispatch('history_query',{'table':table,'limit':100,'order':'asc',**args})
            f=r.query_root/page['path'].split('/')[-1]
            return pq.read_table(f),page
        future=(T+timedelta(days=100)).isoformat()
        rows,page=observed(stop=future)
        self.assertEqual(rows.num_rows,2)
        keys=('cutoff','history_cutoff','history_before_block')
        def check_bounds(page, cutoff, block):
            expected=(T.isoformat(),cutoff.isoformat(),block)
            self.assertEqual(tuple(page[k] for k in keys),expected)
            for tool in ('session_status','history_catalog'):
                self.assertEqual(tuple(r.dispatch(tool,{})[k] for k in keys),expected)
        check_bounds(page,T,None)
        r.dispatch('seal_fit',{})
        rows,page=observed(stop=future)
        self.assertEqual(rows.num_rows,2)  # first signal not yet sent
        check_bounds(page,T,None)
        sig=r.dispatch('current_signal',{})['signal']
        self.assertEqual(r.history.cutoff,T+timedelta(seconds=1))
        self.assertEqual(r.history.before_block,101)
        rows,page=observed(stop=future)
        self.assertEqual(rows['ez_swaps_id'].to_pylist(),['p1','p2','eq'])
        check_bounds(page,T+timedelta(seconds=1),101)
        self.assertEqual(observed('replies',stop=future)[0]['reply_id'].to_pylist(),['p1','p2','eq'])
        self.assertEqual(r.dispatch('current_signal',{})['signal'],sig)
        status=r.dispatch('history_catalog',{})
        self.assertEqual(status['cutoff'],T.isoformat())
        self.assertEqual(status['history_cutoff'],(T+timedelta(seconds=1)).isoformat())
        with self.assertRaises(Rejected):r.dispatch('submit_follow',{'ordinal':2,'follow':True})
        self.assertEqual(r.history.cutoff,T+timedelta(seconds=1))
        r.dispatch('submit_follow',{'ordinal':1,'follow':False})
        rows,page=observed(stop=future)
        self.assertEqual(rows.num_rows,3)  # next signal not yet sent
        check_bounds(page,T+timedelta(seconds=1),101)
        r.dispatch('current_signal',{})
        rows,page=observed(stop=future)
        self.assertEqual(rows['ez_swaps_id'].to_pylist(),['p1','p2','eq','future'])
        check_bounds(page,T+timedelta(seconds=2),102)
        self.assertEqual(r.history.before_block,102)
        # The Agent cannot supply a visibility cutoff, and caller stop can't extend it.
        with self.assertRaises(ValueError):validate('history_query',{'table':'trading','cutoff':future})
        with self.assertRaises(ValueError):r.history.advance_bound(T,99)

    def test_market_tools_use_only_current_issued_signal(self):
        import json
        time=[0];r=self.make_session(lambda:time[0]);self.addCleanup(r.files.close);self.addCleanup(r.history.close)
        with self.assertRaises(Rejected):r.dispatch('token_market_summary',{})
        r.dispatch('seal_fit',{})
        with self.assertRaises(Rejected):r.dispatch('token_ohlcv',{})
        for i in (1,2):
            r.dispatch('current_signal',{})
            m=r.dispatch('token_market_summary',{})
            self.assertEqual(m['rows'],[{'trade_count':1}])
            c=r.dispatch('token_ohlcv',{'limit':1})
            self.assertEqual(c['format'],'memebench-query-v1')
            self.assertEqual(json.loads((r.query_root/Path(c['path']).name).read_text()),{'open':1.0,'close':2.0})
            self.assertEqual(r.evaluation.market_sid,i.to_bytes(16,'big').hex())
            with self.assertRaises(ValueError):validate('token_ohlcv',{'token_address':'other'})
            r.dispatch('submit_follow',{'ordinal':i,'follow':False})
            with self.assertRaises(Rejected):r.dispatch('token_market_summary',{})
    def test_exact_deadline_and_auto_live(self):
        time=[0];r=self.make_session(lambda:time[0]);self.addCleanup(r.files.close);self.addCleanup(r.history.close)
        time[0]=1800*NS
        status=r.dispatch('session_status',{});self.assertEqual(status['phase'],'live')
        self.assertEqual(status['fit_transition'],'fit_deadline')
        self.assertEqual(r.live_end,1890*NS)
        self.assertEqual(r.dispatch('history_query',{'table':'trading','limit':1})['rows'],1)
        r.dispatch('current_signal',{});time[0]=1890*NS
        with self.assertRaises(Rejected):r.dispatch('submit_follow',{'ordinal':1,'follow':False})
        self.assertEqual(r.dispatch('session_status',{})['submitted'],0)
        with self.assertRaises(Rejected):r.score()
        with self.assertRaises(ValueError):validate('submit_follow',{'ordinal':1})
        with self.assertRaises(ValueError):validate('history_query',{'table':'trading','cutoff':'2099-01-01'})

if __name__=='__main__':unittest.main()
