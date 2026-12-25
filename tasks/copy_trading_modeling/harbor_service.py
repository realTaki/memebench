"""One native Harbor Modeling MCP and evaluator-owned chronological session."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import anyio
from mcp import types
from mcp.server import Server


def build_servers(synthetic, persist, response):
    from .native_session import NativeModelingSession
    from .native_mcp import inventory, validate
    from .intake import Binding, resolve_mounts
    from .seeded_roster import SeededRoster, load_seeded_roster, seeded_cutoff, ticks, stamp
    from .history import HistoryCursorError
    from .evidence_projection import history_for_arm, validate_projection
    arm,projection_digest=validate_projection(os.getenv("MEME_EVIDENCE_PROJECTION","full"),os.getenv("MEME_EVIDENCE_PROJECTION_SHA256"))
    evidence=Path(os.getenv("MEME_MCP_EVIDENCE_DIR","/evidence"))
    query_root=Path(os.getenv("MEME_MCP_QUERY_DIR","/queries"))
    shared=Path(os.getenv("MEME_MCP_SHARED_DIR","/input/shared"))
    examples=Path(os.getenv("MEME_MCP_EXAMPLES_DIR","/input/examples"))
    roster_path=Path(os.getenv("MEME_MCP_ROSTER_DIR","/input/roster"))/"roster.json"
    evidence.mkdir(exist_ok=True)
    if not query_root.is_dir():raise ValueError("Missing evaluator query artifact directory")
    seed=int(os.environ["MEME_SEED"]);size=int(os.environ["MEME_SIZE"]);paper=os.environ["MEME_PAPER_SAMPLE"]=="1"
    if synthetic:
        # Invented fixture, not a substitute for release/real-model qualification.
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"kaggle-kit/compatibility"))
        from synthetic_cases import FakeEvaluation
        import pyarrow as pa
        start=datetime(2024,7,1,tzinfo=timezone.utc);end=start+timedelta(days=14)
        cut_ticks,rng=seeded_cutoff(ticks(start),ticks(end),seed);cut=stamp(cut_ticks)
        values=sorted(rng.sample(range(1,4*size+1),size))
        bindings=tuple(Binding(i,0,i-1,cut+timedelta(seconds=v),500+v,v.to_bytes(16,"big")) for i,v in enumerate(values,1))
        roster=SeededRoster(cut,bindings,sha256(b"".join(b.sample_id for b in bindings)).hexdigest(),seed,start,end,paper)
        money=json.loads((examples/"fixture.json").read_text())
        class DynamicFixtureEvaluation(FakeEvaluation):
            def issue_direct(self, group, offset, sid):
                row=super().issue_direct(group, offset, sid)
                row["token_address"]=("c","d","e")[offset % 3]
                return row
            def has_context_tools(self): return True
            def _context(self, sid, name):
                # Invented fixed values only for the native tool-wiring oracle.
                assert sid in self.issued
                if name=="token_market_summary":return pa.Table.from_pylist([{"trade_count":1}])
                assert name=="token_ohlcv"
                return pa.Table.from_pylist([{"bucket_start":cut,"open":1.,"high":1.,"low":1.,"close":1.}])
            def read_row_group(self, group, columns):
                assert group==0 and len(self.issued)==size
                self.score_reads+=1
                return self.table.select(columns)
        evaluator=DynamicFixtureEvaluation(roster)
        rows=evaluator.table.to_pylist()
        for row in rows:
            row["gross_sell_proceeds_usd"]=money["gross_sell_proceeds_usd"]
            row["net_swap_cashflow_usd"]=money["net_swap_cashflow_usd"]
        evaluator.table=pa.Table.from_pylist(rows)
        history=history_for_arm(shared,cut,arm=arm)
    else:
        from tasks.copy_trading_zeroshot.benchmark import Evaluation
        mounts=resolve_mounts(shared,examples,local_fixture=True)
        roster=load_seeded_roster(mounts,roster_path,os.environ["MEME_ROSTER_SHA256"])
        if roster.seed!=seed or roster.size!=size or roster.paper_sample!=paper:raise ValueError("Modeling roster configuration differs")
        evaluator=Evaluation.from_dataset(mounts.shared,task_dataset=mounts.task)
        history=history_for_arm(mounts.shared,roster.cutoff,arm=arm)
    server=Server("memebench-copy-trading-modeling")
    run=None
    limiter=anyio.CapacityLimiter(1)

    @server.list_tools()
    async def tools():
        return inventory()

    def dispatch(name,args):
        nonlocal run
        validate(name,args)
        if run is None:
            # The first status tool call is inside Harbor's actual timed Agent
            # run, before any provider request. Tool discovery starts no clock.
            run=NativeModelingSession(roster,history,evaluator,evidence,query_root,
                                      evidence_projection=arm,evidence_projection_sha256=projection_digest)
        return run.dispatch(name,args)

    @server.call_tool(validate_input=False)
    async def call(name,args):
        try:
            async with limiter:
                value=await anyio.to_thread.run_sync(lambda:dispatch(name,args))
            return response(value)
        except HistoryCursorError as exc:
            return types.CallToolResult(content=[types.TextContent(type="text",text=str(exc))],isError=True)
        except (ValueError,OSError,TypeError,KeyError):
            return types.CallToolResult(content=[types.TextContent(type="text",text="Modeling tool request unavailable or not permitted.")],isError=True)

    def grade():
        if run is None:raise ValueError("No Modeling replay")
        result=run.score()
        admission=os.getenv("MEME_SERVER_ROSTER_ADMISSION_SHA256")
        if admission is not None:result["server_roster_admission_sha256"]=admission
        persist(result.pop("metrics"),**result)
    return {"/mcp":server},grade
