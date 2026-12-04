"""No OpenAI calls, credentials, or real data required."""
import json
import unittest

import pyarrow as pa

from ..._copy_trading_core import Evaluation
from ..._copy_trading_prompts import ROLE_PROMPTS
from ...copy_trading_original.paper_agent.auth import Stop
from .. import CopyTrading
from ..benchmark import AgentView
from . import ROLE_TOOLS, bind_role_tools
from .runner import MAX_REQUESTS, NS, run


PRIVATE = "RAW_THIRD_PARTY_REPLY"
TGT_ONLY = "SEALED_OUTCOME"
SEED_ROW = {"sample_id":"abc", "token_address":"token", "wallet_address":"wallet",
            "first_buy_block_id":100, "first_buy_timestamp":"2025-01-01T01:01:01+00:00",
            "first_trade":{"amount_usd":12.5,"token_quantity":2_000_000,
                           "unit_price_usd":0.000003,"outcome":TGT_ONLY}, "label":TGT_ONLY,
            "outcome":TGT_ONLY,"is_paper_sample":True,"net_swap_cashflow_usd":876543}


class SyntheticEvaluation(Evaluation):
    def __init__(self):
        self.issued={"abc":(0,0,SEED_ROW)}
        self.calls=[]

    def has_context_tools(self): return True
    def token_history(self, sample_id): return self._context(sample_id,"token_history")
    def wallet_history(self, sample_id): return self._context(sample_id,"wallet_history")
    def verify(self,*args): raise AssertionError("Answering agent cannot access verifier")

    def _context(self, sample_id, name, *chart):
        assert sample_id=="abc", "bound sample identity changed"
        self.calls.append((sample_id,name,chart))
        if name=="token_replies":
            return pa.Table.from_pylist([{"text":PRIVATE,"reply_id":"first"}, {"text":PRIVATE,"reply_id":"second"}])
        if name=="token_candlestick_chart":
            return pa.Table.from_pylist([{"image_url":"data:image/png;base64,iVBORw0KGgo=","status":"available"}])
        if name=="wallet_history":
            return pa.Table.from_pylist([{"dex":"example","block_id":99}])
        if name=="timing_amount_quantity":
            return pa.Table.from_pylist([{"status":"train_thresholds_required","matched":None,"amount_usd":12.5}])
        return pa.Table.from_pylist([{"status":"available"}])


def call(name,args=None,**kwargs):
    return dict({"type":"function_call","namespace":NS,"name":name,
                 "arguments":json.dumps(args or {}),"call_id":"id-"+name},**kwargs)


def vote(role):
    keys=ROLE_PROMPTS[role].OUTPUT_SCHEMA["schema"]["properties"]["reasoning"]["required"]
    return [{"role":"assistant","type":"message","content":[{"type":"output_text",
              "text":json.dumps({"result":True,"reasoning":dict.fromkeys(keys,"test")})}]}]


def pilot(task,send,mode="oauth"):
    return run(task,SEED_ROW,model="gpt-6.2-sol",effort="high",auth_mode=mode,send=send)


class ModernPilot(unittest.TestCase):
    def setUp(self):
        self.ev=SyntheticEvaluation()
        self.task=CopyTrading(self.ev)

    def test_real_registry_and_external_boundary(self):
        raw=AgentView(self.ev).for_sample("abc")
        self.assertEqual(len(raw.names),13)
        self.assertEqual(set(raw.names),{n for names in ROLE_TOOLS.values() for n in names})
        for role,count in (("coin",10),("wallet",2),("timing",1)):
            handle=bind_role_tools(role,raw)
            self.assertEqual(len(handle.names),count)
            self.assertEqual(handle.tool_schemas,tuple(
                next(s for s in raw.tool_schemas if s["name"]==n) for n in handle.names))
        self.assertEqual(raw("token_replies")["rows"][0]["text"],PRIVATE)
        coin=bind_role_tools("coin",raw)
        reply=coin("token_replies",offset=1,limit=1)
        self.assertEqual(reply,{"rows":[{"text":None,"text_withheld":True,"reply_id":"second"}],
                               "count":2,"next_offset":None})
        self.assertEqual(bind_role_tools("coin",raw,allow_reply_text=True)("token_replies")["rows"][0]["text"],PRIVATE)
        with self.assertRaises(ValueError): coin("wallet_history")
        with self.assertRaises(ValueError): coin("token_history",offset=-1)
        with self.assertRaises(TypeError): coin("token_history",sample_id="different")

    def test_full_both_modes_multiple_roles_and_tools(self):
        for mode in ("oauth","api-key"):
            started=[]
            all_bodies=[]
            def send(body):
                all_bodies.append(body)
                self.assertFalse(body["store"])
                self.assertTrue(body["stream"])
                self.assertEqual("max_output_tokens" in body,mode=="api-key")
                ns,=body["tools"]
                names=tuple(t["name"] for t in ns["tools"])
                role=next(k for k,v in ROLE_TOOLS.items() if v==names)
                text=json.dumps(body)
                for secret in (PRIVATE,TGT_ONLY,"net_swap_cashflow_usd","876543","is_paper_sample"):
                    self.assertNotIn(secret,text)
                if len(body["input"])==1:
                    started.append(role)
                    if role=="coin": return [call("token_replies",{"limit":1,"offset":1}),
                         call("token_candlestick_chart",{"window_minutes":10,"interval_seconds":30,
                                                         "window_end":"2025-01-01T00:00:00Z"})]
                    return [call(n) for n in names]
                self.assertEqual(len(body["input"]),1+2*(2 if role!="timing" else 1))
                if role=="coin":
                    self.assertIn("text_withheld",text)
                    self.assertIn("data:image/png;base64",text)
                else:
                    self.assertNotIn("image_url",text)
                return vote(role)
            self.assertEqual(pilot(self.task,send,mode),{"coin":True,"wallet":True,"timing":True})
            self.assertEqual(started,list(ROLE_TOOLS))
            self.assertEqual(len(all_bodies),6)
        self.assertIn(("abc","token_candlestick_chart",(10,30,"2025-01-01T00:00:00Z")),self.ev.calls)

    def test_reject_batch_before_dispatch(self):
        for bad in (
            call("wallet_history"),
            call("token_history",{"sample_id":"other"}),
            call("token_history",{"limit":True}),
            call("token_replies",{"offset":-1}),
            call("token_candlestick_chart",{"window_end":"2025-01-01T00:00"}),
            call("token_history",namespace="evil"),
            call("token_launches",call_id="id-token_history"),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises((Stop,ValueError)):
                    pilot(self.task,lambda _: [call("token_history"),bad])
                self.assertEqual(self.ev.calls,[])

    def test_enforced_loop_budget(self):
        calls=[]
        def send(body):
            calls.append(body)
            return [call("token_history",call_id=str(len(calls)))]
        with self.assertRaises(Stop): pilot(self.task,send)
        self.assertEqual(len(calls),MAX_REQUESTS["coin"])
        self.assertEqual(calls[-1]["tool_choice"],"none")
        self.assertEqual(len(self.ev.calls),MAX_REQUESTS["coin"]-1)

    def test_target_only_page_fails_without_reaching_model(self):
        self.ev.token_history=lambda _:pa.Table.from_pylist([{"nested":{"label":TGT_ONLY}}])
        with self.assertRaisesRegex(ValueError,"Evaluator-only"):
            bind_role_tools("coin",AgentView(self.ev).for_sample("abc"))("token_history")
