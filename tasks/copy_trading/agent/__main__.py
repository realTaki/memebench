"""Local modern reference agent CLI, never an original-paper run."""
import argparse
import json
import os
from pathlib import Path
import sys

from ...copy_trading_original.agent import agent as transport, auth
from .contract import ROLE_TOOLS, role_registry
from .runner import MAX_CALLS, MAX_REQUESTS, NAME, run


SERVICE = "org.memebench.modern-agent"
APP_NAME = "MEMEBench Modern Reference Agent"


def _sample_options(p):
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--timing-train-profile", type=Path)


def _run_options(p, *, ensemble):
    p.add_argument("--auth", choices=["oauth", "api-key"], default="oauth")
    p.add_argument("--model", choices=sorted(transport.MODEL), required=True)
    p.add_argument("--effort", choices=sorted(transport.EFFORT), required=True)
    p.add_argument("--allow-raw-replies", action="store_true")
    if ensemble:
        p.add_argument("--score", action="store_true", help="Score majority vote locally after inference")


def main(argv=None, *, role=None):
    description = "Modern MEMEBench; one sample, replaceable reference agent"
    p = argparse.ArgumentParser(description=description if role is None else description + f" ({role} only)")
    if role is None:
        commands = p.add_subparsers(dest="command", required=True)
        login = commands.add_parser("login", help="Owner-operated ChatGPT login")
        login.add_argument("--no-open", action="store_true")
        login.add_argument("--reconsent", action="store_true")
        commands.add_parser("logout", help="Clear modern app OAuth access locally")
        commands.add_parser("models", help="Discover ChatGPT models (no inference)")
        _sample_options(commands.add_parser("inspect", help="Offline registry preflight"))
        run_parser = commands.add_parser("run", help="Run one sample with all three roles")
        _sample_options(run_parser)
        _run_options(run_parser, ensemble=True)
    else:
        if role not in ROLE_TOOLS:
            raise auth.Stop("Unknown modern role")
        p.set_defaults(command="run", score=False)
        _sample_options(p)
        _run_options(p, ensemble=False)
    args = p.parse_args(argv)
    if args.command=="login":
        auth.login(auth.Vault(service=SERVICE), no_open=args.no_open, reconsent=args.reconsent, name=APP_NAME)
        print("ChatGPT plan scope granted for the modern app; no inference performed."); return
    if args.command=="logout":
        v=auth.Vault(service=SERVICE); saved=v.get("profile") or {}
        v.put("profile",{k:saved[k] for k in ("client_id","sub") if k in saved})
        print("Local access removed. Revoke the modern app in ChatGPT Settings to disconnect remotely."); return
    if args.command in ("inspect","run"):
        import pyarrow as pa
        from .. import CopyTrading

        pa.set_cpu_count(1)
        pa.set_io_thread_count(1)
        profile=None
        if args.timing_train_profile:
            with open(args.timing_train_profile,"rb") as f:
                raw=f.read(16_385)
            if len(raw)>16_384: raise auth.Stop("TRAIN profile exceeds size limit")
            profile=json.loads(raw)
        task=CopyTrading.from_dataset(args.dataset,timing_train_profile=profile)
        sample,=task.sample(1,seed=args.seed,scope="all",min_wallet_prior_tokens=16)
        bound=task.for_sample(sample)
        registry={r:list(role_registry(r,bound)) for r in (ROLE_TOOLS if role is None else (role,))}
        if args.command=="inspect":
            print(json.dumps({"app":NAME,"sample_count":1,"seed":args.seed,"scope":"all",
                              "tools":registry,"max_model_requests":MAX_REQUESTS,"max_local_tool_calls":MAX_CALLS}))
            return
    mode=getattr(args,"auth","oauth")
    token=auth.credential(mode,env=os.environ,vault=auth.Vault(service=SERVICE) if mode=="oauth" else None)
    if mode=="oauth":
        models=auth.fetch_json(auth.API+"/models",headers={"Authorization":"Bearer "+token})
        visible={x["slug"] for x in models["models"] if x.get("visibility")=="list"}
        if args.command=="models":
            print(json.dumps(sorted(visible))); return
        if args.model not in visible: raise auth.Stop("Selected model not in the modern app account catalog")
    votes=run(task,sample,model=args.model,effort=args.effort,auth_mode=mode,
              send=lambda body:transport.send(token,body),allow_reply_text=args.allow_raw_replies,role=role)
    report={"app":NAME,"auth":mode,"model":args.model,"effort":args.effort,"decision_count":1,
            "scope":"all","seed":args.seed,"raw_replies_enabled":args.allow_raw_replies,
            "role_votes":votes}
    if role is None:
        report["prediction"]=sum(votes.values())>=2
        if args.score:
            report["correct"]=task.evaluation.verify(sample["sample_id"],report["prediction"])["correct"]
    else:
        report["role"]=role
    print(json.dumps(report))


def entrypoint(*, role=None):
    try: main(role=role)
    except auth.Stop as e: sys.exit(str(e))
    except KeyboardInterrupt: sys.exit("Cancelled")
    except Exception as e: sys.exit("Stopped safely: "+type(e).__name__)


if __name__ == "__main__":
    entrypoint()
