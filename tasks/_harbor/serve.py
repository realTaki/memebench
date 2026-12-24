"""Trusted sidecar. The only public socket serves scoped MCP requests, never grades."""
import asyncio
import json
import signal
import sys
import os
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
import contextlib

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


managers = {}
PERSISTENT = os.getenv("MEME_PERSISTENT") == "1"
READY = Path("/evidence/active.json")
ACTIVATE = Path("/evidence/activate.json")
FAILED = Path("/evidence/activation-error.json")


@asynccontextmanager
async def life(app):
    RESULT.parent.mkdir(exist_ok=True)
    if os.environ["MEME_INPUT_MODE"] not in ("synthetic", "local-release"):
        raise ValueError("Input mode must be explicit")
    if not all(os.statvfs(path).f_flag & os.ST_RDONLY for path in ("/input/shared","/input/examples")):
        raise ValueError("Evaluator inputs must be read-only")

    if PERSISTENT:
        if TASK != "copy_trading_zeroshot":
            raise ValueError("Persistent service is only for independent ZeroShot trials")
        from tasks.copy_trading_zeroshot.harbor_service import build_servers
        task = None
        if not FIXTURE:
            from tasks.copy_trading_zeroshot import CopyTrading
            from tasks.copy_trading_zeroshot.release import verify_files
            shared, examples=Path("/input/shared"),Path("/input/examples")
            verify_files(shared, examples)
            task=CopyTrading.from_dataset(shared,task_dataset=examples)
        activate=asyncio.Event()
        grade=None
        def collect():
            if grade is not None:
                grade()
        loop=asyncio.get_running_loop()
        loop.add_signal_handler(signal.SIGUSR2,activate.set)
        loop.add_signal_handler(signal.SIGUSR1,collect)
        async def cycle():
            nonlocal grade
            while True:
                await activate.wait()
                activate.clear()
                request=json.loads(ACTIVATE.read_text())
                os.environ["MEME_CASE"]=str(request["item"])
                if READY.is_file():
                    prior=json.loads(READY.read_text())
                    archive=Path("/evidence/receipts")/prior["trial"]
                    archive.mkdir(parents=True,exist_ok=True)
                    for path in (RESULT,Path("/evidence/decision.json"),Path("/evidence/provider.jsonl"),Path("/evidence/query-audit.jsonl"),Path("/evidence/query-events.jsonl")):
                        if path.is_file():path.replace(archive/path.name)
                for path in (RESULT,READY,FAILED,Path("/evidence/incomplete"),Path("/evidence/provider.jsonl"),Path("/evidence/query-audit.jsonl"),Path("/evidence/query-events.jsonl")):
                    path.unlink(missing_ok=True)
                grade=None
                endpoints, grade=build_servers(FIXTURE,persist,response,shared_task=task)
                async with AsyncExitStack() as stack:
                    for path, server in endpoints.items():
                        # No transport session/standalone SSE survives an independent
                        # case. The role and case binding live in this server.
                        manager=StreamableHTTPSessionManager(app=server,json_response=True,stateless=True)
                        await stack.enter_async_context(manager.run())
                        managers[path]=manager
                    if os.getenv("MEME_PROVIDER") == "subscription":
                        Path("/evidence/provider.jsonl").touch()
                    READY.write_text(json.dumps(request))
                    await activate.wait()
                    managers.clear()
        worker=asyncio.create_task(cycle())
        def report_worker(task):
            if task.cancelled():return
            error=task.exception()
            if error is not None:
                FAILED.write_text(json.dumps({"error":type(error).__name__}))
                managers.clear()
        worker.add_done_callback(report_worker)
        try:
            yield
        finally:
            worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await worker
    else:
        if TASK == "copy_trading_zeroshot":
            from tasks.copy_trading_zeroshot.harbor_service import build_servers
            endpoints, grade = build_servers(FIXTURE, persist, response)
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
        return await managers[path].handle_request(scope, receive, send)
    return await status(scope, receive, send)


async def health(_):
    if PERSISTENT and FAILED.exists():return PlainTextResponse("activation failed",status_code=503)
    return PlainTextResponse("ready")


from tasks._harbor.provider import relay
routes=[Route("/health",health)]
if os.getenv("MEME_PROVIDER")=="subscription":
    routes.append(Route("/backend-api/codex/responses",relay,methods=["POST"]))
status = Starlette(routes=routes, lifespan=life)
if __name__ == "__main__":
    if len(sys.argv)==4 and sys.argv[1]=="activate" and PERSISTENT:
        from time import sleep
        request={"item":int(sys.argv[2]), "trial":sys.argv[3]}
        ACTIVATE.write_text(json.dumps(request))
        os.kill(1,signal.SIGUSR2)
        for _ in range(600):
            if FAILED.is_file():sys.exit("MCP activation worker failed")
            if READY.is_file() and json.loads(READY.read_text())==request:sys.exit(0)
            sleep(.1)
        sys.exit("MCP new case not ready")
    if sys.argv[1:] == ["collect"] or (PERSISTENT and len(sys.argv)==3 and sys.argv[1]=="collect"):
        if PERSISTENT:
            if len(sys.argv)!=3 or not READY.is_file() or json.loads(READY.read_text())["trial"]!=sys.argv[2]:
                sys.exit("No matching active trial to collect")
        # Harbor invokes this only in the trusted sidecar after stopping main.
        from time import sleep
        os.kill(1, signal.SIGUSR1)
        for _ in range(200):
            if RESULT.is_file(): sys.exit(0)
            if Path("/evidence/incomplete").exists(): break
            sleep(0.05)
        sys.exit("No complete, timely ledger to score")
    uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)
