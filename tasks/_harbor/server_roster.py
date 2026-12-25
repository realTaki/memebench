"""Server-owned seeded roster admission; the host consumes only its receipt.

The task's existing sampler is the authority. The private manifest contains
row bindings (not a copy of examples or evaluator labels) and is written once
by the trusted MCP process before it exposes any Agent tools.
"""
from hashlib import sha256
import json
from pathlib import Path
import re

ORIGIN = "server"
SCHEMA = "memebench-server-roster-v1"
ADMISSION = "roster-admission.json"


def server_owned(env):
    return env.get("MEME_ROSTER_ORIGIN") == ORIGIN


def _request(env, task):
    if task not in ("copy_trading_zeroshot", "copy_trading_modeling"):
        raise ValueError("Unknown server roster task")
    seed, size = int(env["MEME_SEED"]), int(env["MEME_SIZE"])
    paper, commit = env["MEME_PAPER_SAMPLE"], env["MEME_ROSTER_COMMIT"]
    if size < 1 or (task == "copy_trading_zeroshot" and size > 10000):
        raise ValueError("Invalid server roster size")
    if paper not in ("0", "1") or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("Expected declared sample scope and immutable run commit")
    return {"task": task, "commit": commit, "seed": seed, "size": size,
            "paper_sample": paper == "1"}


def _proof(doc, digest, request):
    zero = request["task"] == "copy_trading_zeroshot"
    commit_key, paper_key = ("commit", "paper_only") if zero else ("canonical_commit", "paper_sample")
    identity_key = "queue_sha256" if zero else "ordered_identity_sha256"
    if (doc[commit_key] != request["commit"]
            or doc["seed"] != request["seed"]
            or doc["size"] != request["size"]
            or doc[paper_key] is not request["paper_sample"]
            or len(doc["cases"]) != request["size"]
            or not isinstance(doc["dataset"], dict)
            or not re.fullmatch(r"[a-f0-9]{64}", doc[identity_key])):
        raise ValueError("Server roster differs from its requested cohort")
    return {"schema": SCHEMA, "origin": "mcp-server", **request,
            "dataset": doc["dataset"], "roster_sha256": digest,
            "ordered_identity_sha256": doc[identity_key],
            "identity_field": identity_key}


def _verify(roster_dir, evidence, request):
    raw = (Path(roster_dir) / "roster.json").read_bytes()
    admission = (Path(evidence) / ADMISSION).read_bytes()
    proof = _proof(json.loads(raw), sha256(raw).hexdigest(), request)
    if json.loads(admission) != proof:
        raise ValueError("Server roster admission digest or cohort changed")
    return proof, sha256(admission).hexdigest()


def bootstrap_roster(env, task, shared, examples, roster_dir, evidence):
    """Called by the MCP process once, before readiness; restart never redraws."""
    if not server_owned(env) or env["MEME_INPUT_MODE"] != "local-release":
        raise ValueError("Server roster requires an explicit real release")
    request = _request(env, task)
    roster_dir, evidence = Path(roster_dir), Path(evidence)
    path, admission = roster_dir / "roster.json", evidence / ADMISSION
    if path.exists() != admission.exists():
        raise ValueError("Incomplete server roster admission; preserve job evidence")
    if not path.exists():
        # Exactly the samplers already used for the corresponding native task.
        from tasks.copy_trading_zeroshot.harbor_batch import atomic_json
        args = (Path(shared), Path(examples), request["seed"], request["size"])
        if task == "copy_trading_zeroshot":
            from tasks.copy_trading_zeroshot.harbor_batch import preflight
            doc = preflight(*args[:2], request["commit"], *args[2:], request["paper_sample"])
        else:
            from tasks.copy_trading_modeling.seeded_roster import roster_doc
            doc = roster_doc(*args, request["commit"], request["paper_sample"])
        atomic_json(path, doc)
        proof = _proof(doc, sha256(path.read_bytes()).hexdigest(), request)
        atomic_json(admission, proof)
    proof, admission_digest = _verify(roster_dir, evidence, request)
    if env.get("MEME_ROSTER_SHA256") not in ("", None, proof["roster_sha256"]):
        raise ValueError("Server roster differs from its pinned digest")
    env["MEME_ROSTER_SHA256"] = proof["roster_sha256"]
    env["MEME_SERVER_ROSTER_ADMISSION_SHA256"] = admission_digest
    return proof


def read_admission(env, task):
    """Read the server's immutable proof after health succeeds, never sample."""
    if not server_owned(env):
        return None
    proof, admission_digest = _verify(env["MEME_ROSTER"], env["MEME_JOB_EVIDENCE"], _request(env, task))
    if env.get("MEME_ROSTER_SHA256") not in ("", None, proof["roster_sha256"]):
        raise ValueError("Server roster differs from its pinned digest")
    env["MEME_ROSTER_SHA256"] = proof["roster_sha256"]
    env["MEME_SERVER_ROSTER_ADMISSION_SHA256"] = admission_digest
    return proof
