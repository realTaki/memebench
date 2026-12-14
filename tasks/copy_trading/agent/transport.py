"""Modern Agent wire transport and role-vote validation."""
import json
import re

from .auth import API, Stop, remote
from .prompts import ROLE_PROMPTS
from .json_diagnostics import classify_json_shape

MODEL_EFFORTS = {
    "step-5": {"medium"},
    "gpt-6-luna": {"medium"},
    "gpt-6.2-sol": {"high", "xhigh", "max", "ultra"},
    "gpt-6.2-astra": {"high", "xhigh", "max", "ultra"},
}
MODEL = MODEL_EFFORTS.keys()
EFFORT = set().union(*MODEL_EFFORTS.values())


def exact(value, keys):
    if not isinstance(value,dict) or set(value) != set(keys): raise Stop("Unexpected fields")


def sse(lines):
    parts=[]
    for line in lines:
        line=line.rstrip(b"\r\n")
        if line.startswith(b"data:"): parts.append(line[5:].lstrip(b" "))
        elif not line and parts:
            data=b"\n".join(parts); parts=[]
            if data == b"[DONE]": break
            event=json.loads(data)
            if event["type"] in ("response.failed","response.incomplete","error"):
                raise Stop("Model returned an incomplete or failed response")
            if event["type"]=="response.completed":
                response=event["response"]
                if response.get("status") != "completed" or not isinstance(response.get("output"),list):
                    raise Stop("Invalid completed response")
                return response["output"]
    raise Stop("No completed response in stream")


def send(token, body):
    with remote(API+"/responses", json.dumps(body,allow_nan=False).encode(),{
        "Authorization":"Bearer "+token,"Content-Type":"application/json","Accept":"text/event-stream"}, timeout=300) as rep:
        typ=rep.headers.get("Content-Type","").split(";")[0].strip()
        if typ and typ!="text/event-stream": raise Stop("Expected Responses SSE")
        return sse(rep)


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
