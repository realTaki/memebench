"""Trusted sidecar. The only public socket serves scoped MCP requests, never grades."""
import asyncio
import json
import signal
import sys
import os
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from time import monotonic

from mcp import types
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
import uvicorn

RESULT = Path("/evidence/result.json")
FIXTURE = os.environ["MEME_INPUT_MODE"] == "synthetic"
TASK = os.environ["MEME_TASK"]


def persist(metrics, **evidence):
    # Collected by Harbor from the sidecar, not the answering agent.
    doc = {"task": TASK, "synthetic": FIXTURE, "metrics": metrics, **evidence}
    scratch = RESULT.with_suffix(".partial")
    scratch.write_text(json.dumps(doc, allow_nan=False))
    scratch.replace(RESULT)


def response(data):
    return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(data))],
                                structuredContent={"result": data})


first_access = [None]
managers = {}


@asynccontextmanager
async def life(app):
    RESULT.parent.mkdir(exist_ok=True)
    if os.environ["MEME_INPUT_MODE"] not in ("synthetic", "local-release"):
        raise ValueError("Input mode must be explicit")
    if not all(os.statvfs(path).f_flag & os.ST_RDONLY for path in ("/input/shared","/input/examples")):
        raise ValueError("Evaluator inputs must be read-only")

    if TASK == "copy_trading_zeroshot":
        from tasks.copy_trading_zeroshot.harbor_service import build_servers
        endpoints, grade = build_servers(FIXTURE, persist, response, first_access)
    elif TASK == "copy_trading_modeling":
        from tasks.copy_trading_modeling.harbor_service import build_servers
        endpoints, grade = build_servers(FIXTURE, persist, response)
    else:
        raise ValueError("Unknown task")
    def collect():
        try:
            grade()
        except (ValueError, TypeError, OSError, KeyError):
            Path("/evidence/incomplete").touch()
    asyncio.get_running_loop().add_signal_handler(signal.SIGUSR1, collect)
    async with AsyncExitStack() as stack:
        for path, server in endpoints.items():
            manager = StreamableHTTPSessionManager(app=server, json_response=True)
            await stack.enter_async_context(manager.run())
            managers[path] = manager
        yield


async def app(scope, receive, send):
    path = scope.get("path")
    if scope["type"] == "http" and path in managers:
        if first_access[0] is None:
            first_access[0] = monotonic()
        if TASK == "copy_trading_zeroshot" and monotonic() >= first_access[0]+300:
            return await PlainTextResponse("Expired",status_code=410)(scope,receive,send)
        return await managers[path].handle_request(scope, receive, send)
    return await status(scope, receive, send)


async def health(_):
    return PlainTextResponse("ready")


status = Starlette(routes=[Route("/health",health)], lifespan=life)
if __name__ == "__main__":
    if sys.argv[1:] == ["collect"]:
        # Harbor invokes this only in the trusted sidecar after stopping main.
        from time import sleep
        os.kill(1, signal.SIGUSR1)
        for _ in range(200):
            if RESULT.is_file(): sys.exit(0)
            if Path("/evidence/incomplete").exists(): break
            sleep(0.05)
        sys.exit("No complete, timely ledger to score")
    uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)
