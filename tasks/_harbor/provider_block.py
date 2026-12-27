"""Verify a prospective native blocked-case outcome, never infer from old error text.

The native meter must contain the new explicit event-bound marker. Historical
hash-only receipts are deliberately not accepted by this policy.
"""
import hashlib
import json
from pathlib import Path

POLICY = "explicit-provider-block-v1"
MESSAGE = "Request blocked."
MESSAGE_SHA = hashlib.sha256(MESSAGE.encode()).hexdigest()
METER = Path("/tmp/memebench-provider.jsonl")
KINDS = {"exact_message", "content_filter", "content_policy_violation", "request_blocked"}


def observed_block(path=METER):
    """A stop latch only. This is NOT a receipt qualification."""
    try:lines=path.read_text().splitlines()
    except OSError:return False
    for line in lines:
        try:
            value=json.loads(line)
            if isinstance(value,dict) and isinstance(value.get("provider_block"),dict) and value["provider_block"].get("policy")==POLICY:
                return True
        except (ValueError,TypeError):continue
    return False


def _valid_block(value):
    if not isinstance(value, dict) or value.get("policy") != POLICY or value.get("kind") not in KINDS:
        return False
    return (set(value) == {"policy", "kind", "message"} and value.get("message") == MESSAGE
            if value["kind"] == "exact_message" else set(value) == {"policy", "kind"})


def verify_meter(path, harness, model):
    """Bind the actual native marker and all recorded request boundaries.

    Reject missing, contradictory or unrelated failures. A blocked response
    may have no returned model or usage: never substitute invented identity
    or usage. This proves a provider block, not its underlying cause.
    """
    raw = Path(path).read_bytes()
    rows = [json.loads(line) for line in raw.splitlines() if line]
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("Invalid provider meter")
    blocked = [r for r in rows if "provider_block" in r]
    if not blocked:
        raise ValueError("No explicit prospective provider block")
    if harness not in {"simple-agent", "pi-agent-session", "codex-sdk"} or not isinstance(model, str):
        raise ValueError("Unknown provider block profile")
    requests = {}
    terminals = {}
    marker_ids = set()
    first_block = next(i for i, r in enumerate(rows) if "provider_block" in r)
    for i, row in enumerate(rows):
        event, rid = row.get("event"), row.get("request")
        if event=="native.web_search.observed" or row.get("web_search_observed") is True:
            raise ValueError("Web search conflicts with frozen provider block treatment")
        if event in ("http", "native.turn.requested"):
            if not isinstance(rid, str) or not rid or rid in requests:
                raise ValueError("Duplicate/missing provider request")
            # A new observed request after the block cannot be considered a
            # safely terminated case. Ambiguous concurrent boundaries fail closed.
            if i > first_block:
                raise ValueError("Request observed after provider block")
            requests[rid] = row
        if event in ("response.completed", "response.done", "response.incomplete", "response.failed",
                     "provider_error", "native.turn.completed", "native.turn.failed", "native.turn.interrupted", "transport_error"):
            if not isinstance(rid, str) or rid in terminals or rid not in requests:
                raise ValueError("Unbound or conflicting provider terminal")
            terminals[rid] = row
        if "provider_block" not in row:
            continue
        proof = row["provider_block"]
        if (not _valid_block(proof) or row.get("requested_model") != model or
                row.get("role") not in {"main", "parent", "coin", "wallet", "timing"} or rid not in requests or rid in marker_ids):
            raise ValueError("Invalid provider block marker")
        kind = proof["kind"]
        if harness == "codex-sdk":
            request = requests[rid]
            if (event != "native.turn.failed" or request.get("event") != "native.turn.requested" or
                    request.get("requested_model") != model or row.get("source") != "codex-sdk-turn" or
                    request.get("source") != "codex-sdk-turn" or request.get("role") != row.get("role") or
                    row.get("web_search_mode") != "disabled" or request.get("web_search_mode") != "disabled"):
                raise ValueError("Unbound SDK blocked terminal")
        else:
            status = requests[rid].get("status")
            if event == "http":
                if harness != "simple-agent" or status not in {400, 403}:
                    raise ValueError("HTTP rejection is not an explicit provider block")
            elif event not in {"provider_error", "response.failed", "response.incomplete"} or status != 200:
                raise ValueError("Unbound SSE blocked terminal")
            if kind == "exact_message" and harness == "simple-agent":
                if row.get("error_message_sha256") != MESSAGE_SHA or row.get("error_message_bytes") != len(MESSAGE.encode()):
                    raise ValueError("Block literal differs from real provider message fingerprint")
            if kind=="exact_message" and row.get("error_code") not in (None,"absent","invalid_request_error","request_blocked"):
                raise ValueError("Conflicting provider error code")
            if kind in ("content_filter","content_policy_violation","request_blocked") and event!="response.incomplete" and row.get("error_code")!=kind:
                raise ValueError("Explicit typed provider error differs")
            if event == "response.incomplete" and (kind != "content_filter" or row.get("status") != "incomplete" or row.get("incomplete_reason") != "content_filter"):
                raise ValueError("Not an explicit content-filter terminal")
            if event == "response.failed" and row.get("status") != "failed":
                raise ValueError("Not a failed provider response")
        marker_ids.add(rid)
    for rid, request in requests.items():
        terminal = terminals.get(rid)
        if rid in marker_ids:
            # A marked HTTP error has no SSE terminal. A conflicting later
            # completion of the same request is not a blocked question.
            if terminal and "provider_block" not in terminal:
                raise ValueError("Conflicting blocked response terminal")
            continue
        if terminal and terminal.get("event") in {"response.completed", "response.done", "native.turn.completed"}:
            if harness == "codex-sdk":
                if request.get("event") != "native.turn.requested" or request.get("requested_model") != model or terminal.get("requested_model") != model:
                    raise ValueError("Other SDK request identity differs")
            elif (request.get("status") != 200 or terminal.get("status") != "completed" or not isinstance(terminal.get("model"), str) or
                  not (terminal["model"] == model or terminal["model"].startswith(model + "-20"))):
                raise ValueError("Other native response identity differs")
            continue
        if request.get("event") == "http" and request.get("status") == 429 and request.get("error_code") == "rate_limit_exceeded" and terminal is None:
            continue  # separately observed normal rate-limit response
        raise ValueError("Other unresolved request in provider-blocked case")
    return {"policy": POLICY, "harness": harness, "requested_model": model,
            "kind_counts": {kind: sum(x["provider_block"]["kind"] == kind for x in blocked)
                            for kind in sorted(KINDS) if any(x["provider_block"]["kind"] == kind for x in blocked)},
            "blocked_requests": len(marker_ids), "meter_sha256": hashlib.sha256(raw).hexdigest()}


def valid_receipt(value):
    counts = value.get("kind_counts") if isinstance(value, dict) else None
    return (isinstance(value, dict) and set(value) == {"policy", "harness", "requested_model", "kind_counts", "blocked_requests", "meter_sha256"}
            and value["policy"] == POLICY and isinstance(counts, dict) and 0 < len(counts) <= len(KINDS)
            and set(counts) <= KINDS and all(type(v) is int and v > 0 for v in counts.values())
            and type(value["blocked_requests"]) is int and value["blocked_requests"] == sum(counts.values())
            and value["harness"] in {"simple-agent","pi-agent-session","codex-sdk"} and isinstance(value["requested_model"], str)
            and isinstance(value["meter_sha256"], str) and len(value["meter_sha256"]) == 64
            and all(c in "0123456789abcdef" for c in value["meter_sha256"]))
