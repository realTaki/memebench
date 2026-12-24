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
ERROR_CODES={"server_error","internal_server_error","rate_limit_exceeded","insufficient_quota",
             "invalid_api_key","authentication_error","permission_denied","context_length_exceeded",
             "invalid_request_error","model_not_found","service_unavailable","overloaded",
             "subscription_sharing_usage_limit_exceeded","subscription_sharing_workplace_individual_usage_limit_exceeded"}


def safe_error_code(event):
    response=event.get("response")
    raw=(response.get("error") if isinstance(response,dict) else None) or event.get("error") or {}
    code=raw.get("code") if isinstance(raw,dict) else None
    code=code or event.get("code")
    return code if isinstance(code,str) and code in ERROR_CODES else ("other" if code is not None else None)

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
    if os.getenv("MEME_PROVIDER_AUTH") in ("codex-store","pi-store"):
        # The local marker is not a real credential. The original subscription
        # token stays in the evaluator-only read-only OAuth file.
        if request.headers.get("authorization")!="Bearer memebench-container-relay":
            return PlainTextResponse("Invalid local relay marker",status_code=403)
        auth=json.loads(Path("/run/memebench/provider-auth.json").read_text())
        if os.getenv("MEME_PROVIDER_AUTH")=="codex-store":
            tokens=auth.get("tokens",{}); access=tokens.get("access_token"); account=tokens.get("account_id")
            valid=auth.get("auth_mode")=="chatgpt"
        else:
            tokens=auth.get("openai-codex",{}); access=tokens.get("access"); account=tokens.get("accountId")
            valid=tokens.get("type")=="oauth"
        if not valid or not isinstance(access,str) or not access:
            return PlainTextResponse("Existing Codex subscription OAuth absent",status_code=401)
        headers["authorization"]="Bearer "+access
        if isinstance(account,str):
            headers["chatgpt-account-id"]=account
        headers.setdefault("openai-beta","responses=experimental")
    body=await request.body()
    try:
        encoding=request.headers.get("content-encoding","").lower()
        if encoding=="zstd":
            import pyarrow as pa
            decoded=pa.CompressedInputStream(pa.BufferReader(body),"zstd").read()
        elif encoding=="gzip":
            import gzip
            decoded=gzip.decompress(body)
        elif encoding in ("","identity"):decoded=body
        else:return PlainTextResponse("Unsupported provider payload encoding",status_code=400)
        parsed=json.loads(decoded)
    except (ValueError,TypeError,OSError):return PlainTextResponse("Invalid provider request",status_code=400)
    if parsed.get("model")!="gpt-6-luna" or (parsed.get("reasoning") or {}).get("effort")!="medium":
        return PlainTextResponse("This benchmark requires the configured Luna Medium model",status_code=400)
    # Stop subsequent external calls after an actual subscription rejection;
    # native transport retries cannot expand the authorized subscription scope.
    halted=Path("/evidence/provider-rejected")
    if halted.exists():return PlainTextResponse("Subscription rejected during current job",status_code=403)
    client=httpx.AsyncClient(timeout=httpx.Timeout(None if os.getenv("MEME_TASK")=="copy_trading_modeling" else 300,connect=15),follow_redirects=False,trust_env=False)
    try:
        response=await client.send(client.build_request("POST",ENDPOINT,headers=headers,content=body),stream=True)
    except httpx.HTTPError:
        await client.aclose()
        record({"event":"transport_error","request":request_id},active)
        return PlainTextResponse("Provider transport unavailable",status_code=502)
    if response.status_code in (401,403,429):halted.touch()
    # Keep actual status and optional documented/rate-limit response metadata.
    items=parsed.get("input")
    record({"event":"http","request":request_id,"status":response.status_code,"payload_bytes":len(decoded),
            "input_items":len(items) if isinstance(items,list) else None,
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
                    if event.get("type")=="error":
                        # Persist an enum only, including a later provider error
                        # after response.failed; never save raw messages/objects.
                        record({"event":"provider_error","request":request_id,"error_code":safe_error_code(event)},active)
                    if not terminal_recorded and event.get("type") in ("response.completed","response.done","response.incomplete","response.failed"):
                        terminal_recorded=True
                        terminal=event.get("response") or {}
                        usage=terminal.get("usage") or {}
                        record({"event":event["type"],"request":request_id,"model":terminal.get("model"),"status":terminal.get("status"),
                                "incomplete_reason": (terminal.get("incomplete_details") or {}).get("reason")
                                    if (terminal.get("incomplete_details") or {}).get("reason") in ("max_output_tokens","content_filter") else None,
                                **({"error_code":safe_error_code(event)} if event.get("type")=="response.failed" else {}),
                                "usage":{**{k:usage[k] for k in ("input_tokens","output_tokens","total_tokens") if isinstance(usage.get(k),int)},
                                    **({"cached_input_tokens":usage["input_tokens_details"]["cached_tokens"]}
                                        if isinstance(usage.get("input_tokens_details"),dict) and isinstance(usage["input_tokens_details"].get("cached_tokens"),int) else {})}},active)
                # Bounded line buffer: provider payload/response text never persisted.
                if len(buf)>8_000_000:buf=b""
                yield chunk
        finally:
            await response.aclose()
            await client.aclose()
    return StreamingResponse(stream(),status_code=response.status_code,
                             headers={"content-type":response.headers.get("content-type","application/json")})
