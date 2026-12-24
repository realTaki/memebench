#!/usr/bin/env python3
"""Use the canonical Simple Agent with a Step-5 Responses transport."""
import json
import os
from pathlib import Path
import sys
import threading
import time
from urllib import error, parse, request

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from tasks.copy_trading_zeroshot.agent import transport
from tasks.copy_trading_zeroshot.agent.specialist_protocol import model_reply_fields
from tasks.copy_trading_zeroshot.agent.auth import NoRedirect, Stop
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS
from tasks.copy_trading_zeroshot.agent.mcp_client import with_roles, tool_failure_diagnostics
from tasks.copy_trading_zeroshot.agent.runner import NS as NAMESPACE, run_parent
from tasks.copy_trading_zeroshot.agent.json_diagnostics import json_failure_diagnostics


def wire(body):
    """Map Responses namespaces to equivalent unique function names for Step-5."""
    result=body.copy()
    # Step-5's Responses translation has unverified support for text.format json_schema.
    # Keep the authoritative final-decision JSON validation in transport.final_json.
    result.pop("text", None)
    if "tools" in result:
        projected=[]
        for group in body["tools"]:
            for tool in group["tools"]:
                if group["name"] != NAMESPACE or tool["name"] != "token_candlestick_chart":
                    projected.append(tool)
                    continue
                # Keep the authoritative schema and validator at the MCP host.
                # The sponsor's Responses-compatible translation has not been
                # verified for these advanced JSON Schema keywords. Keep the
                # plain-language dependencies on the provider-facing fields.
                params=tool["parameters"]
                props=params["properties"]
                end={key:value for key,value in props["window_end"].items() if key!="pattern"}
                compatible={key:value for key,value in params.items() if key!="dependentRequired"}
                compatible["properties"]={**props,"window_end":end}
                projected.append({**tool,"parameters":compatible})
        result["tools"]=projected
        if len({t["name"] for t in result["tools"]})!=len(result["tools"]):
            raise Stop("Conflicting Step-5 tool names")
    result["input"]=[{k:v for k,v in item.items() if k!="namespace"} for item in body["input"]]
    return result


def main():
    job=json.load(sys.stdin)
    if (job["harness"],job["model"],job["effort"])!=("simple-agent","step-5","medium"):
        raise Stop("Expected Simple Agent Step-5 Medium")
    deadline = time.monotonic() + job.get("case_timeout_seconds", 300)
    base=os.environ["STEP5_BASE_URL"].rstrip("/")
    url=parse.urlsplit(base)
    if url.scheme!="https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise Stop("STEP5_BASE_URL must be a plain HTTPS base URL")
    token=os.environ["STEP5_API_KEY"]
    if not token or os.environ.get("STEP5_MODEL")!="step-5":
        raise Stop("Set STEP5_API_KEY and STEP5_MODEL=step-5")
    op=request.build_opener(request.ProxyHandler({}),NoRedirect())
    meter=dict(requests=0,metered_requests=0)
    phase="open-mcp"
    lock=threading.Lock()
    def send(body):
        nonlocal phase
        call_phase="parent" if any(t.get("name")=="specialists" for t in body.get("tools",[])) else "provider"
        payload=wire(body)
        req=request.Request(base+"/responses",json.dumps(payload,allow_nan=False).encode(),{
            "Authorization":"Bearer "+token,"Content-Type":"application/json","Accept":"text/event-stream"})
        captured={}
        def lines(rep):
            for line in rep:
                if line.startswith(b"data:"):
                    try:
                        event=json.loads(line[5:])
                        if event.get("type") in ("response.completed","response.done","response.incomplete"):
                            captured.update(event.get("response",{}).get("usage") or {})
                    except (ValueError,TypeError,AttributeError):
                        pass
                yield line
        try:
            with lock:
                phase=call_phase
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Case deadline exceeded")
                meter["requests"] += 1
            with op.open(req, timeout=remaining) as rep:
                if rep.headers.get_content_type()=="application/json":
                    doc=json.loads(rep.read())
                    captured.update(doc.get("usage") or {})
                    if doc.get("status")!="completed":raise Stop("Incomplete Step-5 response")
                    output=doc["output"]
                else:
                    output=transport.sse(lines(rep))
        except error.HTTPError as exc:
            exc.close()
            raise Stop(f"Step-5 HTTP {exc.code}") from None
        finally:
            counts={"input_tokens":captured.get("input_tokens"),"output_tokens":captured.get("output_tokens"),
                "cached_input_tokens":(captured.get("input_tokens_details") or {}).get("cached_tokens")}
            if all(type(v) is int and v>=0 for v in counts.values()) and counts["cached_input_tokens"]<=counts["input_tokens"]:
                with lock:
                    meter["metered_requests"]+=1
                    for k,v in counts.items():meter[k]=meter.get(k,0)+v
                    meter["total_tokens"]=meter["input_tokens"]+meter["output_tokens"]
        groups={t["name"]:g["name"] for g in body.get("tools",[]) for t in g["tools"]}
        for item in output:
            if item.get("type")=="function_call" and item.get("name") in groups:
                item.setdefault("namespace",groups[item["name"]])
        return output
    async def decide(h):
        return await run_parent(h,model="step-5",effort="medium",auth_mode="api-key",send=send,
                                case_timeout_seconds=job.get("case_timeout_seconds",300))
    try:
        result=with_roles(Path(job["mcp_config"]),tuple(ROLE_TOOLS),ROLE_TOOLS,decide)
        answer=dict(follow=result["prediction"],usage=meter)
        print(json.dumps(answer))
    except Exception as exc:
        # Provider and MCP bodies can include case evidence. Expose only our bounded error type.
        def safe_types(e):
            if isinstance(e,BaseExceptionGroup):
                return ",".join(safe_types(inner) for inner in e.exceptions)
            return str(e) if isinstance(e,Stop) else type(e).__name__
        print("Simple Step-5 case stopped:",safe_types(exc),"phase="+phase,file=sys.stderr)
        diagnostics=tool_failure_diagnostics(exc)
        if diagnostics:
            print("Simple Step-5 tool diagnostic:",json.dumps(diagnostics,sort_keys=True),file=sys.stderr)
        shapes=json_failure_diagnostics(exc)
        if shapes:
            print("Simple Step-5 JSON diagnostic:",json.dumps(shapes,sort_keys=True),file=sys.stderr)
        answer=dict(status="error",follow=None,usage=meter,**model_reply_fields(exc))
        print(json.dumps(answer))


if __name__=="__main__":
    main()
