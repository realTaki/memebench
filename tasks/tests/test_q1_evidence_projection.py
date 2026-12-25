"""Real MCP transport, canonical projections, no external data or inference."""
import base64
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import os
from contextlib import asynccontextmanager

import anyio
from mcp import ClientSession
from mcp.shared.memory import create_client_server_memory_streams
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS, EvidenceWithheld
from tasks.copy_trading_zeroshot.agent.mcp_client import RoleConnection
from tasks.copy_trading_zeroshot.agent.runner import NS, tool_output
from tasks.copy_trading_zeroshot.mcp.evidence_projection import (
    ARMS, mask_page, projection_sha256, validate_projection,
)
from tasks.copy_trading_zeroshot.mcp.schema import tool_specs
from tasks.copy_trading_zeroshot.mcp.server import create_server, OBSERVATION_URI, FILE_TOOLS, safe_observation
from pydantic import AnyUrl

# Invented, distinct columns make every intended exclusion visible. This PNG
# fixture is exactly the same bytes across control and the basic-metadata mask.
PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j9XcAAAAASUVORK5CYII="
SAMPLE = {"token_address":"token", "wallet_address":"wallet", "first_buy_block_id":77,
          "first_buy_timestamp":"2024-01-01T00:00:00Z", "first_trade":{"amount_usd":1,"token_quantity":4}}
INITIAL = {"token_address":"token", "name":"TOKEN_NAME","symbol":"TOKEN_SYMBOL",
           "launch_timestamp":"2023-12-31T00:00:00+00:00","launch_block_id":5,
           "launch_tx_id":"launch","creator_address":"creator","pumpfun_pool_address":"pool",
           "description":None,"twitter":None,"telegram":None,"website":None,"uri":"ipfs://invented-initial-metadata"}
BASIC_DIRECT = {"launch_timestamp","launch_block_id","launch_tx_id","creator_address","pumpfun_pool_address","uri"}
ROWS = {
    "token_metadata": [{"name":"TOKEN_NAME","symbol":"TOKEN_SYMBOL","description":"preserve","launch_block_id":5,
                        "creator_address":"creator","has_website":True,"token_address":"token"},
                       {"name":"identity-only","symbol":"I"}],
    "token_market_summary": [{"token_address":"token","launch_block_id":5,"graduated":True,"ath_usd":99,"flow_usd":123}],
    "timing_entry_context": [{"entry_amount_usd":1,"entry_unit_price_usd":.25,"launch_block_id":5,
                              "graduated_before_entry":True,"entry_vs_ath":.33}],
    "token_launches": [{"launch_tx_id":"launch","creator_address":"creator","token_address":"token"}],
    "token_early_buy_signals": [{"first_block":5,"last_block":7,"buyers":3}],
    "token_gradual_bundle_evidence": [{"launch_block":5,"match_count":3}],
    "token_replies": [{"text":"private invented reply","reply_id":1,"reply_timestamp":"2023-12-31T00:00:00Z"}],
    "token_comment_bot": [{"bot_comment_count":12}],
    "token_ohlcv": [{"close":.25}],
    "wallet_rolling_returns": [{"mean_return":.25}],
    "wallet_closed_projects": [{"roi":.25}],
    "wallet_open_positions": [{"mark_usd":4}],
    "token_candlestick_chart": [{"window_minutes":None,"range_start":"start","first_bucket_start":"first",
                                 "n_time_slots":4,"image_url":PNG,"other":"preserve"}],
}
WITHHELD = {
    "no-comments":{"token_replies","token_comment_bot"},
    "no-derived-finance":{"token_ohlcv","token_candlestick_chart","wallet_rolling_returns","wallet_closed_projects","wallet_open_positions"},
}
EXPECTED = {
    ("no-name-symbol","token_metadata"):[dict(r,name=None,symbol=None) for r in ROWS["token_metadata"]],
    ("no-basic-metadata","token_metadata"):[
        {"name":"TOKEN_NAME","symbol":"TOKEN_SYMBOL","description":"preserve","token_address":"token"},
        {"name":"identity-only","symbol":"I"}],
    ("no-basic-metadata","token_market_summary"):[{"token_address":"token","ath_usd":99,"flow_usd":123}],
    ("no-basic-metadata","timing_entry_context"):[{"entry_amount_usd":1,"entry_unit_price_usd":.25,"entry_vs_ath":.33}],
    ("no-basic-metadata","token_launches"):[{"token_address":"token"}],
    ("no-basic-metadata","token_early_buy_signals"):[{"buyers":3}],
    ("no-basic-metadata","token_gradual_bundle_evidence"):[{"match_count":3}],
    ("no-basic-metadata","token_candlestick_chart"):[{"window_minutes":None,"image_url":PNG,"other":"preserve"}],
    ("no-derived-finance","token_market_summary"):[{"token_address":"token","launch_block_id":5,"graduated":True}],
    ("no-derived-finance","timing_entry_context"):[{"entry_amount_usd":1,"entry_unit_price_usd":.25,
                                                    "launch_block_id":5,"graduated_before_entry":True}],
}

def source_rows(name):
    return deepcopy(ROWS.get(name,[{"preserved_signal":1}]))

class Fixture:
    tool_schemas = tool_specs(ROLE_TOOLS["coin"])
    def __call__(self,name,**args):
        rows=source_rows(name)
        if name=="token_candlestick_chart" and args.get("window_minutes"):
            rows[0]["window_minutes"]=args["window_minutes"]
        return {"rows":rows,"count":37,"next_offset":17}
    def run_with_tool(self,callback,sample,*,role):
        return callback(system="fixture",user="Task evidence.\nObservation: "+json.dumps(sample),tools=self)

@asynccontextmanager
async def connect(server):
    async with create_client_server_memory_streams() as (client_streams,server_streams):
        async with anyio.create_task_group() as tg:
            tg.start_soon(server.run,*server_streams,server.create_initialization_options())
            async with ClientSession(*client_streams) as client:
                await client.initialize()
                yield client
            tg.cancel_scope.cancel()

def expected(arm,name):
    return deepcopy(EXPECTED.get((arm,name),source_rows(name)))

class ProjectionTests(unittest.TestCase):
    def assert_direct(self, observation, arm, metadata):
        # Independent expected direct mask, not recomputation using production code.
        expected = dict(metadata)
        if arm == "no-name-symbol":
            expected.update(name=None,symbol=None)
        if arm == "no-basic-metadata":
            for key in BASIC_DIRECT:
                expected.pop(key)
                self.assertNotIn(key,observation)
        for key,value in expected.items():
            self.assertEqual(observation[key],value,(arm,key))
        self.assertIn("first_trade",observation)
        self.assertNotIn("sample_id",observation)
        self.assertNotIn("outcome",observation)

    def test_pinned_treatment(self):
        digest=projection_sha256()
        self.assertEqual(len(digest),64)
        self.assertEqual(validate_projection(),("full",digest))
        for arm in ARMS:
            self.assertEqual(validate_projection(arm,digest),(arm,digest))
        for arm,value in [("not-an-arm",digest),("no-comments",None),("full","wrong"),("no-comments","wrong")]:
            with self.assertRaises(ValueError): validate_projection(arm,value)
        raw=Fixture()("token_metadata")
        self.assertIs(mask_page("full","token_metadata",raw),raw)
        self.assertIsNotNone(raw["rows"][0]["name"])

    def test_direct_metadata_is_bound_and_label_free(self):
        user = "Case\nObservation: " + json.dumps(SAMPLE)
        for metadata in ({**INITIAL, "token_address":"different"}, {**INITIAL, "outcome":"label"}):
            with self.assertRaises(ValueError):
                safe_observation(user,initial_metadata=metadata)

    def test_sidecar_job_treatment_bound_to_scored_receipt(self):
        from tasks.copy_trading_zeroshot import harbor_service as service
        fixture=Path(service.__file__).resolve().parents[1]/"_harbor"/"fixture"
        synthetic_case=service.synthetic_case
        def synthetic_local(ordinal,shared,examples,seed,size):
            return synthetic_case(ordinal,fixture/"shared",fixture/"examples",seed,size)
        async def exercise():
            digest=projection_sha256()
            for arm in ARMS:
                with tempfile.TemporaryDirectory() as directory:
                    root=Path(directory)
                    (root/"evidence").mkdir()
                    (root/"queries"/"case-001").mkdir(parents=True)
                    def local_path(value):
                        return root/str(value).lstrip("/")
                    receipts=[]
                    env={"MEME_CASE":"1","MEME_SEED":"42","MEME_SIZE":"3",
                         "MEME_QUERY_ARTIFACTS":"1","MEME_EVIDENCE_PROJECTION":arm,
                         "MEME_EVIDENCE_PROJECTION_SHA256":digest}
                    from mcp import types
                    def response(data):
                        return types.CallToolResult(content=[types.TextContent(type="text",text=json.dumps(data))],
                                                    structuredContent={"result":data})
                    with (patch.dict(os.environ,env,clear=False), patch.object(service,"Path",local_path),
                          patch.object(service,"synthetic_case",synthetic_local),
                          patch.object(service,"case_initial_metadata",
                                       side_effect=lambda shared,sample,**kw:{**INITIAL,"token_address":sample["token_address"]}) as meta_call):
                        endpoints,grade=service.build_servers(True,lambda metrics,**record:receipts.append((metrics,record)),response)
                        meta_call.assert_called_once()
                        _,sample,_=synthetic_local(1,fixture/"shared",fixture/"examples",42,3)
                        metadata={**INITIAL,"token_address":sample["token_address"]}
                        async with connect(endpoints["/mcp"]) as c:
                            got=await c.call_tool("get_case",{})
                            direct=got.structuredContent["result"]["observation"]
                            self.assert_direct(direct,arm,metadata)
                        for role in ROLE_TOOLS:
                            async with connect(endpoints[f"/{role}/mcp"]) as c:
                                obs=json.loads((await c.read_resource(AnyUrl(OBSERVATION_URI))).contents[0].text)
                                role_direct=json.loads(obs["user"].split("\nObservation: ",1)[1])
                                self.assertEqual(role_direct,direct)
                                self.assert_direct(role_direct,arm,metadata)
                                result=await c.call_tool("token_comment_bot",{})
                                self.assertFalse(result.isError)
                                if arm=="no-comments":
                                    self.assertEqual(result.structuredContent,{"evidence_withheld":True})
                                else:self.assertIn("rows",result.structuredContent)
                        # All these calls were small statistics/withheld; no file was opened.
                        self.assertEqual(list((root/"queries"/"case-001").iterdir()),[])
                        async with connect(endpoints["/mcp"]) as c:
                            result=await c.call_tool("submit_follow",{"follow":False})
                            self.assertEqual(result.structuredContent,{"result":{"accepted":True}})
                        grade()
                        self.assertEqual(len(receipts),1)
                        metrics,record=receipts[0]
                        self.assertEqual(record["evidence_projection"],arm)
                        self.assertEqual(record["evidence_projection_sha256"],digest)
                        self.assertEqual(record["signal_identity_policy"],service.SIGNAL_IDENTITY_POLICY)
                        self.assertEqual(record["status"],"submitted")
                        self.assertIs(record["follow"],False)
                        self.assertEqual(record,json.loads((root/"evidence"/"decision.json").read_text()))
        anyio.run(exercise)

    def test_real_mcp_all_roles_arms_inline_and_artifact(self):
        async def exercise():
            for artifact in (False,True):
                with tempfile.TemporaryDirectory() as directory:
                    root=Path(directory)
                    control_catalog={}
                    # Default and explicit full must be indistinguishable.
                    for arm in (None,*ARMS):
                        arm_name=arm or "full"
                        for role in ROLE_TOOLS:
                            out=root/f"{arm or 'default'}-{role}";out.mkdir()
                            audit=out/"audit.jsonl"
                            server=create_server(Fixture(),SAMPLE,role,run_binding="x"*16,initial_metadata=INITIAL,
                                **({"evidence_projection":arm} if arm is not None else {}),
                                **({"artifact_root":out,"artifact_audit":audit} if artifact else {}))
                            async with connect(server) as c:
                                listed=(await c.list_tools()).model_dump()
                                obs=(await c.read_resource(AnyUrl(OBSERVATION_URI))).model_dump()
                                if arm is None: control_catalog[role]=(listed,obs)
                                else:self.assertEqual(listed,control_catalog[role][0])
                                if arm=="full":self.assertEqual(obs,control_catalog[role][1])
                                obs_data=json.loads((await c.read_resource(AnyUrl(OBSERVATION_URI))).contents[0].text)
                                obs_case=json.loads(obs_data["user"].split("\nObservation: ",1)[1])
                                self.assert_direct(obs_case,arm_name,INITIAL)
                                self.assertEqual(len(listed["tools"]),18)
                                specs={s["name"]:s for s in Fixture.tool_schemas}
                                for name in ROLE_TOOLS[role]:
                                    before=set(out.iterdir())
                                    response=await c.call_tool(name,{})
                                    key=f"{artifact}/{arm}/{role}/{name}"
                                    if name in WITHHELD.get(arm_name,set()):
                                        self.assertFalse(response.isError,key)
                                        self.assertEqual(response.structuredContent,{"evidence_withheld":True},key)
                                        self.assertEqual(before,set(out.iterdir()),key)
                                        self.assertNotIn("row count",json.dumps(response.structuredContent),key)
                                        # Normal tool unavailability, never a model/infra fault.
                                        rc=RoleConnection(c,{"role":role,"allow_reply_text":True},Fixture.tool_schemas)
                                        with self.assertRaises(EvidenceWithheld): await rc.call(name)
                                        parts=await tool_output({"name":name,"namespace":NS,"arguments":"{}"},specs,rc)
                                        self.assertFalse(parts.page_received,key)
                                        self.assertIn("Evidence unavailable",parts[0]["text"],key)
                                        self.assertEqual(before,set(out.iterdir()),key)
                                        continue
                                    self.assertFalse(response.isError,key)
                                    page=response.structuredContent
                                    rows=expected(arm_name,name)
                                    self.assertEqual((page["count"],page["next_offset"]),(37,17),key)
                                    if artifact and name in FILE_TOOLS:
                                        self.assertEqual(page["rows"],len(rows),key)
                                        actual=[json.loads(l) for l in (out/Path(page["path"]).name).read_text().splitlines()]
                                        if name=="token_candlestick_chart":
                                            self.assertEqual(len(page["images"]),1,key)
                                            self.assertEqual((out/Path(page["images"][0]).name).read_bytes(),base64.b64decode(PNG.split(",")[1]),key)
                                            for row in rows: row["image_path"]=page["images"][0];row.pop("image_url")
                                        self.assertEqual(actual,rows,key)
                                        self.assertEqual(page["columns"],sorted({k for r in rows for k in r}),key)
                                    else:
                                        self.assertEqual(page["rows"],rows,key)
                                        self.assertEqual(before,set(out.iterdir()),key)
                                    if arm_name=="full" and name in {"token_comment_bot","token_history"}:
                                        rc=RoleConnection(c,{"role":role,"allow_reply_text":True},Fixture.tool_schemas)
                                        parts=await tool_output({"name":name,"namespace":NS,"arguments":"{}"},specs,rc)
                                        self.assertTrue(parts.page_received,key)
                                        visible=json.loads(parts[0]["text"])
                                        if artifact and name in FILE_TOOLS:
                                            self.assertEqual(visible["format"],"memebench-query-v1",key)
                                        else:self.assertEqual(visible["rows"],rows,key)
                                if arm_name=="no-basic-metadata":
                                    result=await c.call_tool("token_candlestick_chart",{"window_minutes":15})
                                    page=result.structuredContent
                                    if artifact:
                                        row=json.loads((out/Path(page["path"]).name).read_text())
                                    else:row=page["rows"][0]
                                    self.assertEqual(row["range_start"],"start")
                                    self.assertEqual(row["first_bucket_start"],"first")
        anyio.run(exercise)

    def test_large_summary_falls_back_to_existing_artifact(self):
        async def exercise():
            from tasks.copy_trading_zeroshot.mcp import server as service
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory)
                cserver=create_server(Fixture(),SAMPLE,"coin",artifact_root=root,artifact_audit=root/"audit")
                with patch.object(service,"MAX_PAGE_BYTES",1):
                    async with connect(cserver) as c:
                        value=await c.call_tool("token_comment_bot",{})
                        self.assertFalse(value.isError)
                        self.assertEqual(value.structuredContent["format"],"memebench-query-v1")
                        self.assertTrue((root/Path(value.structuredContent["path"]).name).is_file())
        anyio.run(exercise)


if __name__=="__main__": unittest.main()
