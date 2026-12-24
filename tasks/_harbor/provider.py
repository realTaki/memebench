"""Evaluator-owned relay to the one original subscription inference endpoint."""
import json
import os
from pathlib import Path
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
    headers={k:v for k,v in request.headers.items() if k.lower() not in EXCLUDED}
    headers["accept-encoding"]="identity"
    client=httpx.AsyncClient(timeout=httpx.Timeout(300,connect=15),follow_redirects=False,trust_env=False)
    try:
        response=await client.send(client.build_request("POST",ENDPOINT,headers=headers,content=await request.body()),stream=True)
    except httpx.HTTPError:
        await client.aclose()
        record({"event":"transport_error"},active)
        return PlainTextResponse("Provider transport unavailable",status_code=502)
    # Keep actual status and optional documented/rate-limit response metadata.
    record({"event":"http","status":response.status_code,
            "quota":{k:response.headers[k] for k in ("x-codex-primary-used-percent","x-codex-secondary-used-percent") if k in response.headers}},active)
    async def stream():
        buf=b""
        try:
            async for chunk in response.aiter_bytes():
                buf+=chunk
                lines=buf.split(b"\n")
                buf=lines.pop()
                for line in lines:
                    if not line.startswith(b"data:"):continue
                    try: event=json.loads(line[5:].strip())
                    except (ValueError,UnicodeError):continue
                    if event.get("type") in ("response.completed","response.done","response.incomplete","response.failed"):
                        terminal=event.get("response") or {}
                        usage=terminal.get("usage") or {}
                        record({"event":event["type"],"model":terminal.get("model"),"status":terminal.get("status"),
                                "usage":{k:usage[k] for k in ("input_tokens","output_tokens","total_tokens") if isinstance(usage.get(k),int)}},active)
                # Bounded line buffer: provider payload/response text never persisted.
                if len(buf)>8_000_000:buf=b""
                yield chunk
        finally:
            await response.aclose()
            await client.aclose()
    return StreamingResponse(stream(),status_code=response.status_code,
                             headers={"content-type":response.headers.get("content-type","application/json")})
