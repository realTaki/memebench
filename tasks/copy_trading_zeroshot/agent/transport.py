"""Shared response-schema validation for native task adapters."""
import json
import re

from .auth import Stop
from .prompts import ROLE_PROMPTS
from .json_diagnostics import classify_json_shape

MODEL_EFFORTS = {
    "gpt-6-luna": {"medium"},
    "gpt-6.2-sol": {"high", "xhigh", "max", "ultra"},
    "gpt-6.2-astra": {"high", "xhigh", "max", "ultra"},
}
MODEL = MODEL_EFFORTS.keys()
EFFORT = set().union(*MODEL_EFFORTS.values())


def exact(value, keys):
    if not isinstance(value,dict) or set(value) != set(keys): raise Stop("Unexpected fields")


_FENCED_JSON = re.compile(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", re.I | re.S)


def parse_json_object(text):
    """Parse a JSON object from raw JSON or a single whole-fenced JSON block."""
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise Stop("Duplicate decision field")
        return result

    if not isinstance(text, str):
        exc = Stop("Expected a JSON decision")
        exc.json_shape_diagnostic = classify_json_shape(text)
        raise exc
    stripped = text.strip()
    candidates = [stripped]
    fence = _FENCED_JSON.fullmatch(stripped)
    if fence:
        candidates.append(fence.group(1).strip())
    for candidate in candidates:
        try:
            obj = json.loads(candidate, object_pairs_hook=unique)
        except (ValueError, TypeError, RecursionError):
            continue
        if isinstance(obj, dict):
            return obj
    exc = Stop("Expected a JSON decision")
    exc.json_shape_diagnostic = classify_json_shape(text)
    raise exc


def final_json(output):
    messages=[o for o in output if o.get("type")=="message" and o.get("role")=="assistant"]
    if any(x.get("type") not in ("message","reasoning") for x in output) or len(messages)!=1:
        raise Stop("Expected one final decision, no more tools")
    if any(p.get("type")!="output_text" for p in messages[0]["content"]): raise Stop("Not a modern role decision")
    try:
        text="".join(p["text"] for p in messages[0]["content"])
    except (KeyError, TypeError):
        exc=Stop("Expected a JSON decision")
        exc.json_shape_diagnostic=classify_json_shape(None)
        raise exc from None
    return parse_json_object(text)


def final_vote(role, output):
    obj=final_json(output)
    exact(obj,("reasoning","result"))
    keys=ROLE_PROMPTS[role].OUTPUT_SCHEMA["schema"]["properties"]["reasoning"]["required"]
    exact(obj["reasoning"],keys)
    if type(obj["result"]) is not bool or not all(type(v) is str for v in obj["reasoning"].values()):
        raise Stop("Malformed modern role output")
    return obj["result"]  # never log free-text reasoning or supplied evidence
