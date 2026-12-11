"""Bounded, payload-free shape diagnostics. Never used to accept or repair output."""
import json
import re

SHAPES=frozenset({"non_text","empty","oversized","whole_fenced_json_object",
                  "whole_fenced_other","wrapped_json_object","invalid_or_other"})
MAX_CHARS=64_000


def _unique(pairs):
    value=dict(pairs)
    if len(value)!=len(pairs): raise ValueError
    return value


def _constant(_):
    raise ValueError


_DECODER=json.JSONDecoder(object_pairs_hook=_unique,parse_constant=_constant)


def _object(text):
    value,end=_DECODER.raw_decode(text)
    return isinstance(value,dict) and not text[end:].strip()


def classify_json_shape(text):
    """Return only an enum; bounded inspection of already-rejected text."""
    if type(text) is not str: return "non_text"
    if len(text)>MAX_CHARS: return "oversized"
    text=text.strip()
    if not text: return "empty"
    fence=re.fullmatch(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```",text,re.I|re.S)
    if fence:
        try:
            if _object(fence.group(1).strip()): return "whole_fenced_json_object"
        except (ValueError,TypeError,RecursionError):
            pass
        return "whole_fenced_other"
    # A single unambiguous object surrounded by plain text. No scanning/recovery.
    start=text.find("{")
    if start>=0:
        prefix=text[:start]
        try:
            value,end=_DECODER.raw_decode(text,start)
            suffix=text[end:]
            if (isinstance(value,dict) and (prefix.strip() or suffix.strip())
                    and not any(c in prefix+suffix for c in '{}[]"`')):
                return "wrapped_json_object"
        except (ValueError,TypeError,RecursionError):
            pass
    return "invalid_or_other"


def json_failure_diagnostics(exc):
    """Collect enum-only error attributes for operator logs, never raw text."""
    if isinstance(exc,BaseExceptionGroup):
        return [row for child in exc.exceptions for row in json_failure_diagnostics(child)]
    shape=getattr(exc,"json_shape_diagnostic",None)
    if type(shape) is str and shape in SHAPES:
        return [{"phase":"final_json","shape":shape}]
    return []
