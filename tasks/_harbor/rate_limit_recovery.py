"""Explicit same-account, one-case recovery from a stopped native HTTP 429.

This is host-only. It neither calls a model nor changes participant retries.
The native account read is the backend permission, not an inference from
quota percentages. The original sealed answers and failed attempt stay put.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import selectors
import subprocess
import time

ORIGINAL_SOURCE = "86859c78a238f5ff1f9a5e56555060999add9f97"
CLEAN_MCP_SOURCE = "3f91bd57ac79d4e90af82e76d1a3184df20b6c39"
ORIGINAL_JOB = "copy_trading_zeroshot-d1d5763d7d63"
ORIGINAL_PLAN_SHA = "abdcd0cb0999bb6611a455ddb404c7fda4ed277f4af5e38ebf95b3dd62776645"
ORIGINAL_ROSTER_SHA = "4bd7eb1b565bd141caff4c7c6078f9e89cb9c297752d98501f01f2c509fd81c3"
ORIGINAL_ENTRY = "benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/config.json"
REASON = "upstream_http_429_ordinary_usage_reconfirmed"
STATUS_NAME = "native-rate-status-recovery.json"
CERTIFICATE = "tasks/_harbor/reviewed-luna-recovery-source.json"
ROOT = Path(__file__).resolve().parents[2]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def instant(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def read_status(output):
    """Supported native Codex app-server status only; no thread/model/credit."""
    process = subprocess.Popen(["codex", "app-server", "--listen", "stdio://"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    deadline = time.monotonic() + 35
    pending = b""
    def send(value):
        process.stdin.write(json.dumps(value).encode()+b"\n")
        process.stdin.flush()
    def response(request_id):
        nonlocal pending
        while time.monotonic() < deadline:
            if b"\n" not in pending:
                if not selector.select(1):
                    continue
                chunk = process.stdout.read1(65536)
                require(bool(chunk), "Native account status process exited")
                pending += chunk
                continue
            line, pending = pending.split(b"\n", 1)
            try:
                doc = json.loads(line)
            except ValueError:
                continue
            if doc.get("id") == request_id:
                require("error" not in doc, "Native account status request rejected")
                return doc.get("result") or {}
        raise ValueError("Native account status unavailable")
    try:
        send({"method":"initialize","id":1,"params":{"clientInfo":{"name":"memebench-quota-check",
              "title":None,"version":"1"},"capabilities":None}})
        response(1)
        send({"method":"initialized"})
        send({"method":"account/rateLimits/read","id":2,
              "params":{"supportsLunaReserve":False,"excludeResetCreditDetails":True}})
        raw = response(2)
        profile = json.loads((Path.home()/".pi/agent/auth.json").read_text()).get("openai-codex",{})
        same = bool(raw.get("accountId")) and bool(profile.get("accountId")) and raw["accountId"]==profile["accountId"]
        def safe(snapshot):
            if not isinstance(snapshot, dict):
                return None
            result = {k:snapshot.get(k) for k in ("limitId","normalModelSlug","spendControlReached","rateLimitReachedType")}
            for key in ("primary","secondary"):
                window = snapshot.get(key)
                if isinstance(window,dict):
                    result[key] = {k:window.get(k) for k in ("usedPercent","windowDurationMins","resetsAt")}
            return result
        doc = {"read_at_utc":datetime.now(timezone.utc).isoformat(),
               "native_cli":"codex account/rateLimits/read", "same_pi_native_oauth_account":same,
               "ordinaryUsageAllowed":raw.get("ordinaryUsageAllowed"),"default":safe(raw.get("rateLimits")),
               "limits":{k:safe(v) for k,v in (raw.get("rateLimitsByLimitId") or {}).items()},
               "model_calls":0,"reserve_fallback":False}
        # Exclusive create: do not silently rewrite an earlier status.
        with Path(output).open("x") as f:
            json.dump(doc,f,indent=2)
            f.write("\n")
        return doc
    finally:
        selector.close()
        process.terminate()
        try:
            process.wait(5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def quota_permits(doc, failed_at):
    """Check the affirmative backend permission on the same ordinary account."""
    require(doc.get("native_cli") in ("codex account/rateLimits/read","codex-cli 0.180.0 account/rateLimits/read")
            and doc.get("same_pi_native_oauth_account") is True and doc.get("ordinaryUsageAllowed") is True
            and doc.get("model_calls")==0 and doc.get("reserve_fallback") is False
            and instant(doc["read_at_utc"])>instant(failed_at), "Missing affirmative ordinary same-account status after failure")
    require(isinstance(doc.get("default"),dict), "Missing default quota status")
    for row in [doc["default"], *doc.get("limits",{}).values()]:
        require(isinstance(row,dict) and row.get("spendControlReached") is not True
                and row.get("rateLimitReachedType") is None, "Ordinary account still limited")
        for window in (row.get("primary"),row.get("secondary")):
            if window is not None:
                require(0<=window["usedPercent"]<100, "Reported quota exhausted")
    return True


def exact_original(job):
    job = Path(job)
    plan = json.loads((job/"batch-plan.json").read_text())
    require(job.name==ORIGINAL_JOB and digest(job/"batch-plan.json")==ORIGINAL_PLAN_SHA
            and digest(job/"private/roster.json")==ORIGINAL_ROSTER_SHA
            and plan["commit"]==ORIGINAL_SOURCE and plan["configuration"]==ORIGINAL_ENTRY
            and plan["size"]==200 and plan["requested_model"]=="gpt-6-luna"
            and plan["harness"]=="simple-agent", "Not the explicitly reviewed Luna Simple 152-case recovery")
    return plan


def valid_429(events, requested, diagnostic, *, receipt):
    from tasks.copy_trading_zeroshot.harbor_batch import exact_provider_models
    http=[e for e in events if e.get("event")=="http"]
    terms=[e for e in events if e.get("event")=="response.completed"]
    require(len(http)>=2 and len(terms)==len(http)-1 and len(events)==len(http)+len(terms)
            and events[-1]==http[-1] and http[-1].get("status")==429
            and all(e.get("status")==200 for e in http[:-1])
            and [e.get("request") for e in http[:-1]]==[e.get("request") for e in terms]
            and len({e.get("request") for e in http})==len(http)
            and exact_provider_models(terms,requested)
            and all(e.get("status")=="completed" and e.get("usage") for e in terms)
            and '"http_status": 429' in diagnostic and '"provider_event": "absent"' in diagnostic
            and '"failure": "incomplete_response"' in diagnostic
            and receipt.get("actual_http_requests")==len(http)
            and receipt.get("completed_terminals")==len(terms)
            and receipt.get("failed_terminals")==0, "Not the exact unsealed HTTP429 with missing terminal")
    return True


def reviewed_status(job, receipt, trial):
    exact_original(job)
    path=Path(job)/"private"/STATUS_NAME
    require(receipt.get("ordinary_status_sha256")==digest(path),"Native ordinary-usage status receipt changed")
    quota_permits(json.loads(path.read_text()),trial["agent_execution"]["finished_at"])
    return True


def source_equivalence(original, current, configuration):
    """Only this exact original cohort/profile and an exact reviewed host tree.

    The certificate is tracked, contains exact Git blob digests and binds the
    clean evaluator to the original immutable participant source. Never allow
    arbitrary edits to the generic resume allowlist.
    """
    if original!=ORIGINAL_SOURCE or configuration!=ORIGINAL_ENTRY:
        return False
    from tasks.copy_trading_zeroshot.evaluation_identity import evaluator_identity
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=ROOT,stderr=subprocess.DEVNULL)
    try:
        cert=json.loads(git("show",f"{current}:{CERTIFICATE}"))
    except (subprocess.CalledProcessError,ValueError):
        return False
    if cert.get("original_agent_source")!=ORIGINAL_SOURCE or cert.get("clean_mcp_source")!=CLEAN_MCP_SOURCE:
        return False
    hashes=cert.get("host_runtime_sha256",{})
    if not hashes or any(sha256(git("show",f"{current}:{path}")).hexdigest()!=digest for path,digest in hashes.items()):
        return False
    changed=set(git("diff","--name-only",CLEAN_MCP_SOURCE,current,"--","tasks").decode().splitlines())
    if changed != set(hashes)|{CERTIFICATE}:
        return False
    old=evaluator_identity(root=ROOT,commit=ORIGINAL_SOURCE)
    clean=evaluator_identity(root=ROOT,commit=CLEAN_MCP_SOURCE)
    new=evaluator_identity(root=ROOT,commit=current)
    if any(old.get(k)!=clean.get(k) for k in old.keys()|clean.keys()
           if k not in ("tasks/_harbor/outcome.py","tasks/copy_trading_zeroshot/harbor_batch.py")):
        return False
    if any(clean.get(k)!=new.get(k) for k in clean.keys()|new.keys()
           if k not in ("tasks/copy_trading_zeroshot/harbor_batch.py","tasks/copy_trading_zeroshot/score_run.py")):
        return False
    return (dict(cert.get("original_evaluator_identity",{}))==old
            and dict(cert.get("clean_evaluator_identity",{}))==clean
            and dict(cert.get("recovery_evaluator_identity",{}))==new
            and git("show",f"{ORIGINAL_SOURCE}:{ORIGINAL_ENTRY}")==git("show",f"{current}:{ORIGINAL_ENTRY}"))


def empty_successor_files(job, next_trial):
    """The actual Harbor scheduler was interrupted during pre-agent creation.

    No result JSON or provider call is invented. Verify the exact empty
    retained scheduler/telemetry files, and refuse any execution artifact.
    """
    job=Path(job); nxt=job/next_trial
    require(nxt.name.startswith("case-154__"),"Wrong queued successor")
    require(not (nxt/"result.json").exists(),"Successor has a native result")
    files=[p for p in nxt.rglob("*") if p.is_file()]
    require(files==[nxt/"trial.log"] and files[0].stat().st_size==0,"Unexpected successor trial evidence")
    telemetry=job/"private/agent-telemetry/case-154"
    files2=sorted(p for p in telemetry.rglob("*") if p.is_file())
    require({p.name for p in files2}=={"native-tools.jsonl","provider.jsonl","session.jsonl"}
            and all(p.stat().st_size==0 for p in files2),"Successor consumed native inference or tool work")
    return [*files,*files2]
