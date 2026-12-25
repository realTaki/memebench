"""One trusted ZeroShot trial. Harbor owns the decision deadline."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import anyio

from mcp import types
from mcp.server import Server

from .harbor_batch import atomic_json, load_case, synthetic_case
from .mcp.server import create_server, safe_observation
from .mcp.evidence_projection import validate_projection
from .mcp._data.initial_token_metadata import SIGNAL_IDENTITY_POLICY, signal_metadata_proof_sha256
from .score_run import replay_issued, replay_metrics

def case_initial_metadata(shared, sample, *, fixture):
    if fixture:
        return None
    from .mcp._data.initial_token_metadata import issued_initial_metadata
    return issued_initial_metadata(shared,sample)


def build_servers(fixture, persist, response, shared_task=None):
    evidence=Path(os.getenv("MEME_MCP_EVIDENCE_DIR","/evidence"))
    query_base=Path(os.getenv("MEME_MCP_QUERY_DIR","/queries"))
    shared=Path(os.getenv("MEME_MCP_SHARED_DIR","/input/shared"))
    examples=Path(os.getenv("MEME_MCP_EXAMPLES_DIR","/input/examples"))
    roster_path=Path(os.getenv("MEME_MCP_ROSTER_DIR","/input/roster"))/"roster.json"
    ordinal = int(os.environ["MEME_CASE"])
    seed, size = int(os.environ["MEME_SEED"]), int(os.environ["MEME_SIZE"])
    digest = os.environ.get("MEME_ROSTER_SHA256","")
    # This environment belongs to the evaluator lane; participants cannot
    # choose treatment. Default and explicit full expose identical evidence.
    projection, projection_digest = validate_projection(
        os.getenv("MEME_EVIDENCE_PROJECTION","full"),
        os.getenv("MEME_EVIDENCE_PROJECTION_SHA256"))

    if fixture:
        task, sample, scoring = synthetic_case(ordinal, shared, examples, seed, size)
        sid, release = scoring["sample_id"], None
    else:
        from . import CopyTrading
        from .release import verify_files
        if shared_task is None:
            verify_files(shared, examples)
        task = shared_task or CopyTrading.from_dataset(shared, task_dataset=examples)
        if shared_task is not None:
            task.evaluation.issued.clear()
        sample, roster = load_case(task, roster_path, digest, ordinal)
        if (seed,size) != (roster["seed"],roster["size"]):
            raise ValueError("Trial seed or size differs from roster")
        release, sid = roster["release"], sample["sample_id"]
    binding = uuid4().hex
    query_root=query_base/f"case-{ordinal:03d}" if os.getenv("MEME_QUERY_ARTIFACTS")=="1" else None
    query_audit=(evidence/"query-audit.jsonl") if query_root is not None else None
    query_events=(evidence/"query-events.jsonl") if query_root is not None else None
    if query_audit is not None:query_audit.touch();query_events.touch()
    # All three roles use one Evaluation and cached CanonicalHistoryReader.
    # PyArrow ParquetFile handles and lazy caches must not be used concurrently.
    tool_limiter = anyio.CapacityLimiter(1)
    metadata = case_initial_metadata(shared, sample, fixture=fixture)
    roles = {role: create_server(task, sample, role, run_binding=binding,artifact_root=query_root,artifact_audit=query_audit,query_events=query_events,tool_limiter=tool_limiter,
                                 evidence_projection=projection,initial_metadata=metadata)
             for role in ("coin", "wallet", "timing")}
    decision = Server("copy-trading-zeroshot")
    # Never expose the evaluator-only sample ID, release, or outcome to main.
    public = json.loads(safe_observation("Case\nObservation: " + json.dumps(sample),
                                        initial_metadata=metadata,evidence_projection=projection).split("\nObservation: ",1)[1])
    answer_path = (evidence/"decision.json")
    answer = {"item": ordinal, "sample_id": sid, "release": release, "synthetic": fixture,
              "seed": seed, "size": size, "roster_sha256": digest,
              "evidence_projection": projection, "evidence_projection_sha256": projection_digest,
              "signal_identity_policy": SIGNAL_IDENTITY_POLICY,"signal_metadata_proof_sha256":signal_metadata_proof_sha256(getattr(getattr(task,"evaluation",None),"examples_version",1)),
              "status": "unanswered", "follow": None, "submitted_at": None}
    admission=os.getenv("MEME_SERVER_ROSTER_ADMISSION_SHA256")
    if admission is not None:answer["server_roster_admission_sha256"]=admission
    atomic_json(answer_path, answer)

    @decision.list_tools()
    async def tools():
        return [
            types.Tool(name="get_case", description="Read the one issued historical trade (no future outcomes).",
                       inputSchema={"type":"object","properties":{},"additionalProperties":False}),
            types.Tool(name="submit_follow", description="Seal the Boolean decision for this case.",
                       inputSchema={"type":"object","properties":{"follow":{"type":"boolean"}},
                                    "required":["follow"],"additionalProperties":False}),
        ]

    @decision.call_tool()
    async def call(name, args):
        nonlocal answer
        if name == "get_case" and args == {}:
            return response({"ordinal": ordinal, "observation": public})
        if answer["status"] != "unanswered" or name != "submit_follow" or set(args) != {"follow"} or type(args["follow"]) != bool:
            raise ValueError("A single Boolean is required")
        sealed = {**answer, "status": "submitted", "follow": args["follow"],
                  "submitted_at": datetime.now(timezone.utc).isoformat()}
        atomic_json(answer_path, sealed)
        answer = sealed
        return response({"accepted":True})

    def grade():
        record = json.loads(answer_path.read_text())
        # Do not classify timeouts here. The host reconciles Harbor's actual
        # phase timestamps and exception with this durable receipt.
        metrics = None
        if record["status"] == "submitted":
            follow = record["follow"]
            if fixture:
                row = {**scoring, "sample_id": bytes.fromhex(sid)}
                metrics, _ = replay_metrics([(sid, follow, row)])
            else:
                metrics, _ = replay_issued(task.evaluation, [(sid, follow)])
        persist(metrics, **record)

    return {"/mcp": decision, **{f"/{k}/mcp":v for k,v in roles.items()}}, grade
