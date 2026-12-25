"""Keep analysis as a model message, separate from measured tool activity."""
from .auth import Stop


def model_reply_fields(exc):
    """Classify only confirmed terminal reply failures, never provider failures."""
    reason = getattr(exc, "reply_error", None)
    if reason in ("invalid_final_output", "missing_specialist_analysis"):
        return {"reason": reason}
    return {}


def analysis_report(role, output):
    """Pass assistant analysis through without interpreting votes or citations."""
    messages = ["".join(part["text"] for part in item["content"])
                for item in output if item["type"] == "message"]
    text = "\n".join(messages)
    if not text.strip():
        exc = Stop("Empty specialist analysis")
        if messages:
            exc.reply_error = "missing_specialist_analysis"
        raise exc
    return {"role": role, "analysis": text}


def valid_assistant_messages(output):
    """Validate the provider envelope, not the content of the analysis."""
    return all(
        o.get("role") == "assistant"
        and o.get("phase") in (None, "commentary", "final_answer")
        and isinstance(o.get("content"), list)
        and all(isinstance(p, dict) and p.get("type") == "output_text"
                and type(p.get("text")) is str for p in o["content"])
        for o in output if o.get("type") == "message"
    )
