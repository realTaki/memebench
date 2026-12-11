"""Versioned specialist handoffs; trusted evidence is compiled by the host."""
from copy import deepcopy
import re

from .auth import Stop

LEGACY_JSON_V1 = "legacy_json_v1"
NATURAL_ANALYSIS_V1 = "natural_analysis_v1"
LEGACY_JSON_REPAIR_V1 = "legacy_json_repair_v1"
SPECIALIST_PROTOCOLS = (LEGACY_JSON_V1, NATURAL_ANALYSIS_V1, LEGACY_JSON_REPAIR_V1)
REFERENCE = re.compile(r"(?<![A-Za-z0-9_])e[1-9][0-9]*(?![A-Za-z0-9_])")


def analysis_report(role, output, ledger):
    """Compile final assistant prose separately from trusted evidence.

    Prose is untrusted analysis. Only the separate evidence array attests facts,
    selected from this specialist's already-issued tool ledger. References are
    optional: ordinary prose receives a deterministic host-selected evidence set.
    """
    if not isinstance(output, list) or any(not isinstance(o, dict) or o.get("type") not in ("message", "reasoning") for o in output):
        raise Stop("Expected a final specialist analysis")
    messages = [o for o in output if o.get("type") == "message"]
    if len(messages) != 1 or messages[0].get("role") != "assistant":
        raise Stop("Expected one final specialist analysis")
    content = messages[0].get("content")
    if not isinstance(content, list) or not content or any(not isinstance(p, dict) or p.get("type") != "output_text" or type(p.get("text")) is not str for p in content):
        raise Stop("Expected specialist analysis text")
    text = "".join(p["text"] for p in content)
    if not text.strip():
        raise Stop("Empty specialist analysis")
    cited = list(dict.fromkeys(m.group() for m in REFERENCE.finditer(text) if m.group() in ledger))[:3]
    if cited:
        selected = cited
        selection = "issued_references"
    else:
        # Prefer measured scalar facts over page counts, keeping ledger order.
        informative = [key for key, fact in ledger.items() if fact["field"] != "rows_returned"]
        selected = (informative + [key for key in ledger if key not in informative])[:3]
        selection = "host_selected"
    if not selected:
        raise Stop("Specialist analysis requires tool evidence")
    # A free-text reference is never allowed to invent or enlarge provenance.
    analysis = REFERENCE.sub(lambda m: m.group() if m.group() in selected else "[unattached reference]", text)
    return {"role": role, "analysis": analysis,
            "evidence": [{"id": key, **deepcopy(ledger[key])} for key in selected],
            "evidence_selection": selection}


def valid_progress_messages(output):
    """Progress text may accompany calls, but it is never parsed as a report."""
    return all(
        o.get("role") == "assistant"
        and isinstance(o.get("content"), list)
        and bool(o["content"])
        and all(isinstance(p, dict) and p.get("type") == "output_text"
                and type(p.get("text")) is str for p in o["content"])
        for o in output if o.get("type") == "message"
    )
