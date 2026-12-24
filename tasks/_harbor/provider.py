"""Evaluator-owned relay to the one original subscription inference endpoint."""
import json
import os
from pathlib import Path
from uuid import uuid4
import httpx
from starlette.requests import Request
from starlette.responses import StreamingResponse, PlainTextResponse

ENDPOINT = "https://chatgpt.com/backend-api/codex/responses"
METER = Path("/evidence/provider.jsonl")
# Hop-by-hop headers and credentials are never logged; upstream certificate
# validation and hostname verification stay enabled.
EXCLUDED = {"host","connection","transfer-encoding","content-length","accept-encoding",
            "proxy-authorization","proxy-connection","upgrade","keep-alive","te","trailer"}
def record(row,active):
    try:
        if Path("/evidence/active.json").read_bytes()!=active:return
    except FileNotFoundError:
        return
    with METER.open("a") as out:
        out.write(json.dumps(row, allow_nan=False)+"\n")
        out.flush()
        os.fsync(out.fileno())

async def relay(request: Request):
    if not METER.exists() or not request.headers.get("authorization","").startswith("Bearer "):
        return PlainTextResponse("No active authorized inference phase",status_code=403)
    active=Path("/evidence/active.json").read_bytes()
    request_id=uuid4().hex
    headers={k:v for k,v in request.headers.items() if k.lower() not in EXCLUDED}
    headers["accept-encoding"]="identity"
    if os.getenv("MEME_PROVIDER_AUTH")=="codex-store":
        # The local marker is not a real credential. The original subscription
        # token stays in the evaluator-only read-only OAuth file.
        if request.headers.get("authorization")!="Bearer memebench-container-relay":
            return PlainTextResponse("Invalid local relay marker",status_code=403)
        auth=json.loads(Path("/run/memebench/codex-auth.json").read_text())
        tokens=auth.get("tokens",{})
        access=tokens.get("access_token")
        if auth.get("auth_mode")!="chatgpt" or not isinstance(access,str) or not access:
            return PlainTextResponse("Existing Codex subscription OAuth absent",status_code=401)
        headers["authorization"]="Bearer "+access
        if isinstance(tokens.get("account_id"),str):
            headers["chatgpt-account-id"]=tokens["account_id"]
        headers.setdefault("openai-beta","responses=experimental")
    client=httpx.AsyncClient(timeout=httpx.Timeout(300,connect=15),follow_redirects=False,trust_env=False)
    try:
        response=await client.send(client.build_request("POST",ENDPOINT,headers=headers,content=await request.body()),stream=True)
    except httpx.HTTPError:
        await client.aclose()
        record({"event":"transport_error","request":request_id},active)
        return PlainTextResponse("Provider transport unavailable",status_code=502)
    # Keep actual status and optional documented/rate-limit response metadata.
    record({"event":"http","request":request_id,"status":response.status_code,
            "quota":{k:response.headers[k] for k in ("x-codex-primary-used-percent","x-codex-secondary-used-percent") if k in response.headers}},active)
    async def stream():
        buf=b""
        terminal_recorded=False
        try:
            async for chunk in response.aiter_bytes():
                buf+=chunk
                lines=buf.split(b"\n")
                buf=lines.pop()
                for line in lines:
                    if not line.startswith(b"data:"):continue
                    try: event=json.loads(line[5:].strip())
                    except (ValueError,UnicodeError):continue
                    if not terminal_recorded and event.get("type") in ("response.completed","response.done","response.incomplete","response.failed"):
                        terminal_recorded=True
                        terminal=event.get("response") or {}
                        usage=terminal.get("usage") or {}
                        record({"event":event["type"],"request":request_id,"model":terminal.get("model"),"status":terminal.get("status"),
                                "incomplete_reason": (terminal.get("incomplete_details") or {}).get("reason")
                                    if (terminal.get("incomplete_details") or {}).get("reason") in ("max_output_tokens","content_filter") else None,
                                "usage":{k:usage[k] for k in ("input_tokens","output_tokens","total_tokens") if isinstance(usage.get(k),int)}},active)
                # Bounded line buffer: provider payload/response text never persisted.
                if len(buf)>8_000_000:buf=b""
                yield chunk
        finally:
            await response.aclose()
            await client.aclose()
    return StreamingResponse(stream(),status_code=response.status_code,
                             headers={"content-type":response.headers.get("content-type","application/json")})
