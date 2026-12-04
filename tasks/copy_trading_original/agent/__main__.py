"""Run from the repository root: python -m tasks.copy_trading_original.agent --help."""
import argparse
import json
import os
from pathlib import Path
import sys

from . import agent, auth
from .mcp_client import with_roles


def _run_options(p):
    p.add_argument("--mcp-config", type=Path, required=True, help="Owner-provisioned, role-bound MCP endpoints")
    p.add_argument("--auth", choices=["oauth", "api-key"], default="oauth")
    p.add_argument("--model", required=True, choices=sorted(agent.MODEL))
    p.add_argument("--effort", required=True, choices=sorted(agent.EFFORT))
    p.add_argument("--allow-raw-comments", action="store_true")


def main(argv=None, *, role=None):
    description = "MEMEBench single-owner, one-decision original-tool pilot"
    parser = argparse.ArgumentParser(description=description if role is None else description + f" ({role} only)")
    if role is None:
        commands = parser.add_subparsers(dest="command", required=True)
        p = commands.add_parser("login", help="Continue with ChatGPT in your own terminal")
        p.add_argument("--no-open", action="store_true")
        p.add_argument("--reconsent", action="store_true", help="Explicitly review the plan-use grant again")
        commands.add_parser("logout", help="Clear local MEMEBench access for both task modes")
        commands.add_parser("models", help="List account-visible OAuth model slugs (no inference)")
        p = commands.add_parser("prepare", help="Offline only: precompute one candidate, never certify paper membership")
        p.add_argument("--dataset", type=Path, required=True)
        p.add_argument("--seed", type=int, default=42)
        p.add_argument("--output", type=Path, required=True)
        p.add_argument("--allow-raw-comments", action="store_true")
        _run_options(commands.add_parser("run", help="MCP only: three role endpoints for one reviewed case; at most six model requests"))
    else:
        if role not in agent.FIELDS:
            raise auth.Stop("Unknown original role")
        parser.set_defaults(command="run")
        _run_options(parser)
    args = parser.parse_args(argv)
    if args.command=="run" and args.effort not in agent.MODEL_EFFORTS[args.model]:
        parser.error("Effort not enabled for the selected model")
    if args.command=="login":
        auth.login(auth.Vault(),no_open=args.no_open,reconsent=args.reconsent)
        print("ChatGPT plan scope granted for both MEMEBench task modes; no inference performed."); return
    if args.command=="logout":
        v=auth.Vault(); saved=v.get("profile") or {}
        v.put("profile",{k:saved[k] for k in ("client_id","sub") if k in saved})
        print("Local access removed for both task modes. Revoke MEMEBench in ChatGPT Settings to disconnect remotely."); return
    if args.command=="prepare":
        fixture=agent.prepare(args.dataset,args.seed,args.allow_raw_comments)
        encoded=json.dumps(fixture,allow_nan=False).encode()
        # Exclusive open: never replace an older reviewed fixture or follow a symlink.
        with os.fdopen(os.open(args.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as out:
            out.write(encoded)
        print("Offline candidate, not a verified paper row. Fixture SHA256:",agent.digest(fixture)); return
    def access(mode):
        token=auth.credential(mode,env=os.environ)
        if mode!="oauth": return token,None
        catalog=auth.fetch_json(auth.API+"/models",headers={"Authorization":"Bearer "+token})
        return token,{x["slug"] for x in catalog["models"] if x.get("visibility")=="list"}
    if args.command=="models":
        _,visible=access("oauth"); print(json.dumps(sorted(visible))); return
    selected=tuple(agent.FIELDS) if role is None else (role,)
    registry={r:("copytrading_original",) for r in selected}
    async def consume(handles):
        token,visible=access(args.auth)
        if visible is not None and args.model not in visible: raise auth.Stop("Selected model not in the account catalog")
        votes=await agent.run(handles,args.model,args.effort,lambda body:agent.send(token,body))
        report={"auth":args.auth,"model":args.model,"effort":args.effort,"decision_count":1,"role_votes":votes,
                "examples_per_role":2,"evidence_transport":"mcp"}
        if role is not None: report["role"]=role
        return report
    print(json.dumps(with_roles(args.mcp_config,selected,registry,consume,allow_reply_text=args.allow_raw_comments)))


def entrypoint(*, role=None):
    try: main(role=role)
    except auth.Stop as e: sys.exit(str(e))
    except KeyboardInterrupt: sys.exit("Cancelled")
    except Exception as e:
        # Never surface response content, a private callback URL or credentials.
        sys.exit("Stopped safely: "+type(e).__name__)


if __name__ == "__main__":
    entrypoint()
