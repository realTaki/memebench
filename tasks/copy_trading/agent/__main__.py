"""Local modern reference agent CLI, never an original-paper run."""
import argparse
import json
import os
import signal
from pathlib import Path
import sys

from . import auth, transport
from ..prediction import BINARY_V1, PROTOCOLS
from .contract import ROLE_TOOLS
from .mcp_client import with_roles
from .runner import NAME, run, run_parent


def _mcp_options(p):
    p.add_argument("--mcp-config", type=Path, required=True, help="Owner-provisioned, role-bound MCP endpoints")
    p.add_argument("--allow-raw-replies", dest="allow_raw_replies", action="store_true", default=True,
                   help="Permit endpoints configured to return raw reply text (default: enabled)")
    p.add_argument("--withhold-raw-replies", dest="allow_raw_replies", action="store_false",
                   help="Disallow raw reply text from MCP endpoints")


def _run_options(p):
    _mcp_options(p)
    p.add_argument("--auth", choices=["oauth", "api-key"], default="oauth")
    p.add_argument("--model", choices=sorted(transport.MODEL), required=True)
    p.add_argument("--effort", choices=sorted(transport.EFFORT), required=True)


def _access(mode):
    token=auth.credential(mode,env=os.environ)
    if mode != "oauth": return token,None
    models=auth.fetch_json(auth.API+"/models",headers={"Authorization":"Bearer "+token})
    return token,{x["slug"] for x in models["models"] if x.get("visibility")=="list"}


def main(argv=None, *, role=None):
    description = "MEMEBench simple_agent; one case, coordinator with optional analyst consultations"
    p = argparse.ArgumentParser(description=description if role is None else description + f" ({role} only)")
    if role is None:
        commands = p.add_subparsers(dest="command", required=True)
        login = commands.add_parser("login", help="Owner-operated ChatGPT login")
        login.add_argument("--no-open", action="store_true")
        login.add_argument("--reconsent", action="store_true")
        commands.add_parser("logout", help="Clear local MEMEBench access for both task modes")
        commands.add_parser("models", help="Discover ChatGPT models (no inference)")
        _mcp_options(commands.add_parser("inspect", help="Inspect assigned MCP tools without model inference"))
        run_parser = commands.add_parser("run", help="Run one sample with optional specialists")
        _run_options(run_parser)
        run_parser.add_argument("--prediction-protocol", choices=PROTOCOLS, default=BINARY_V1,
                                help="Source-outcome contract (default: historical Boolean)")
    else:
        if role not in ROLE_TOOLS:
            raise auth.Stop("Unknown modern role")
        p.set_defaults(command="run")
        _run_options(p)
    args = p.parse_args(argv)
    if args.command=="run" and args.effort not in transport.MODEL_EFFORTS[args.model]:
        p.error("Effort not enabled for the selected model")
    if args.command=="login":
        auth.login(auth.Vault(), no_open=args.no_open, reconsent=args.reconsent)
        print("ChatGPT plan scope granted for both MEMEBench task modes; no inference performed."); return
    if args.command=="logout":
        v=auth.Vault(); saved=v.get("profile") or {}
        v.put("profile",{k:saved[k] for k in ("client_id","sub") if k in saved})
        print("Local access removed for both task modes. Revoke MEMEBench in ChatGPT Settings to disconnect remotely."); return
    if args.command=="models":
        _,visible=_access("oauth"); print(json.dumps(sorted(visible))); return
    selected=tuple(ROLE_TOOLS) if role is None else (role,)
    async def consume(handles):
        if args.command=="inspect":
            return {"app":NAME,"tools":{r:list(h.names) for r,h in handles.items()},
                    "case_timeout_seconds":300}
        token,visible=_access(args.auth)
        if visible is not None and args.model not in visible:
            raise auth.Stop("Selected model not in the account catalog")
        run_args=dict(model=args.model,effort=args.effort,auth_mode=args.auth,
                      send=lambda body:transport.send(token,body))
        report={"app":NAME,"auth":args.auth,"model":args.model,"effort":args.effort,"decision_count":1,
                "evidence_transport":"mcp"}
        if role is None: report.update(await run_parent(handles,prediction_protocol=args.prediction_protocol,**run_args))
        else: report.update(role=role,role_votes=await run(handles,**run_args))
        return report
    if args.command == "inspect":
        print(json.dumps(with_roles(args.mcp_config,selected,ROLE_TOOLS,consume,allow_reply_text=args.allow_raw_replies)))
        return

    def expired(_signum, _frame):
        raise TimeoutError("Case exceeded 300 seconds")

    previous = signal.signal(signal.SIGALRM, expired)
    signal.alarm(300)
    try:
        print(json.dumps(with_roles(args.mcp_config,selected,ROLE_TOOLS,consume,allow_reply_text=args.allow_raw_replies)))
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def entrypoint(*, role=None):
    try: main(role=role)
    except auth.Stop as e: sys.exit(str(e))
    except KeyboardInterrupt: sys.exit("Cancelled")
    except TimeoutError: sys.exit("Case timed out")
    except Exception as e: sys.exit("Stopped safely: "+type(e).__name__)


if __name__ == "__main__":
    entrypoint()
