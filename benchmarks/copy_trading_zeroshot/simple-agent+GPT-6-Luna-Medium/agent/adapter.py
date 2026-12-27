#!/usr/bin/env python3
"""Canonical Simple loop with explicit subscription OAuth or API-key transport."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import httpx

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT))
from tasks.copy_trading_zeroshot.agent import transport
from tasks.copy_trading_zeroshot.agent.specialist_protocol import model_reply_fields
from tasks.copy_trading_zeroshot.agent.prompts import MODERN_SYSTEM
from tasks.copy_trading_zeroshot.agent.auth import Stop
from tasks.copy_trading_zeroshot.agent.contract import ROLE_TOOLS, EvidenceBoundaryError, EvidenceTimeout
from tasks.copy_trading_zeroshot.agent.mcp_client import with_roles, tool_failure_diagnostics
from tasks.copy_trading_zeroshot.agent.runner import run_parent, TrackedTurn
from tasks.copy_trading_zeroshot.agent.json_diagnostics import SHAPES
from tasks._harbor.session_log import SessionLog
from tasks._harbor.provider_block import observed_block
from tasks.copy_trading_zeroshot.agent.local_trace import LocalTrace, emit as trace_emit

# Explicit model and effort allowlist, scoped to this adapter process.
MODELS=("gpt-6-luna","gpt-6.1-terra","gpt-6.2-sol","gpt-6.2-astra","gpt-6.3-astra","step-5")

class CaseTimeout(Stop):
    """Keep case deadlines identifiable through MCP context cleanup."""


def error_diagnostic(exc, checkpoint):
    """Bounded structural diagnostics: never serialize exceptions or frame locals."""
    phases = {
        ("tasks.copy_trading_zeroshot.agent.runner", "run_parent"): "parent_loop",
        ("tasks.copy_trading_zeroshot.agent.runner", "_run_role"): "specialist_loop",
        ("tasks.copy_trading_zeroshot.agent.runner", "decode_args"): "tool_argument_validation",
        ("tasks.copy_trading_zeroshot.agent.runner", "tool_output"): "tool_result_processing",
        ("tasks.copy_trading_zeroshot.agent.specialist_protocol", "analysis_report"): "specialist_analysis",
        ("tasks.copy_trading_zeroshot.agent.transport", "final_json"): "model_final_parse",
        ("tasks.copy_trading_zeroshot.agent.transport", "exact"): "model_final_validation",
        ("tasks.copy_trading_zeroshot.agent.contract", "project_page"): "tool_page_projection",
        ("tasks.copy_trading_zeroshot.agent.contract", "role_registry"): "tool_registry_validation",
        ("tasks.copy_trading_zeroshot.agent.mcp_client", "_connect"): "mcp_setup",
        ("tasks.copy_trading_zeroshot.agent.mcp_client", "call"): "mcp_tool_call",
        ("tasks.copy_trading_zeroshot.agent.mcp_client", "config"): "mcp_config",
    }
    categories = (
        ((CaseTimeout, TimeoutError, subprocess.TimeoutExpired, EvidenceTimeout, httpx.TimeoutException), "timeout"),
        ((EvidenceBoundaryError,), "evidence_boundary"),
        ((Stop,), "contract_stop"),
        ((json.JSONDecodeError,), "invalid_json"),
        ((KeyError,), "missing_field"),
        ((IndexError,), "invalid_index"),
        ((TypeError,), "type_error"),
        ((ValueError,), "value_error"),
        ((ConnectionError,httpx.TransportError), "connection_error"),
        ((OSError,), "os_error"),
        ((RuntimeError,), "runtime_error"),
    )
    leaves = []
    pending = [(exc, 0)]
    visited = 0
    truncated = False
    while pending and visited < 64 and len(leaves) < 16:
        leaf, depth = pending.pop()
        visited += 1
        if isinstance(leaf, BaseExceptionGroup):
            if depth >= 16:
                truncated = True
                continue
            children = leaf.exceptions
            # Keep bounded work even if a dependency creates a huge group.
            available = max(0, 64 - visited - len(pending))
            truncated |= len(children) > available
            pending.extend((child, depth + 1) for child in reversed(children[:available]))
            continue
        category = next((label for types, label in categories if isinstance(leaf, types)), "other_error")
        phase = checkpoint["phase"]
        source = "last_checkpoint"
        tb = leaf.__traceback__
        for _ in range(64):
            if tb is None:
                break
            key = (tb.tb_frame.f_globals.get("__name__"), tb.tb_frame.f_code.co_name)
            if key in phases:
                phase, source = phases[key], "traceback"
            tb = tb.tb_next
        # SDK background request failures may emerge from context teardown,
        # without the original RoleConnection.call frame. Preserve class and
        # the sanitized transport source rather than only a shared checkpoint.
        if isinstance(leaf,httpx.TimeoutException):
            phase,source="mcp_transport","exception_type"
        detail = {"category": category, "phase": phase, "phase_source": source,
                  "exception_kind": type(leaf).__name__ if type(leaf).__name__ in ("TimeoutError","ReadTimeout","ConnectTimeout","WriteTimeout","PoolTimeout","EvidenceTimeout","CaseTimeout","TimeoutExpired","TransportError","ReadError","ConnectError","RemoteProtocolError") else "other"}
        # Inspect only approved enum/counter attributes, never exception text or replies.
        shape = getattr(leaf, "json_shape_diagnostic", None)
        if type(shape) is str and shape in SHAPES:
            detail["json_shape"] = shape
        leaves.append(detail)
    return {"event": "simple_oauth_error", "phase": checkpoint["phase"],
            "last_model_role": checkpoint["role"], "leaves": leaves,
            "tool_failures": tool_failure_diagnostics(exc)[:16],
            "truncated": bool(truncated or pending)}


def body_role(body):
    groups=body.get("tools",[])
    if not groups or groups[0].get("name")=="specialists":return "parent"
    names={t["name"] for g in groups for t in g["tools"]}
    names.discard("local_shell")
    for role,tools in ROLE_TOOLS.items():
        if names==set(tools) and (body["instructions"]==MODERN_SYSTEM[role] or body["instructions"].startswith(MODERN_SYSTEM[role]+"\n")):return role
    raise Stop("Unrecognized canonical role tool set")

def record_usage(meter, usage, *, allow_missing_cache=False):
    """Accumulate only fully observed optional counters, including explicit zeroes."""
    counts = {"input_tokens": usage.get("input"), "output_tokens": usage.get("output"),
              "cached_input_tokens": usage.get("cached_input")}
    def valid(n):
        return type(n) is int and n >= 0
    cached=counts["cached_input_tokens"]
    if not valid(counts["input_tokens"]) or not valid(counts["output_tokens"]):
        return
    if cached is None and allow_missing_cache:
        pass
    elif not valid(cached) or cached>counts["input_tokens"]:
        return
    meter["metered_requests"] += 1
    for name in ("input_tokens","output_tokens"):
        meter[name]=meter.get(name,0)+counts[name]
    if valid(cached) and (meter["metered_requests"]==1 or "cached_input_tokens" in meter):
        meter["cached_input_tokens"]=meter.get("cached_input_tokens",0)+cached
    else:
        meter.pop("cached_input_tokens",None)
    meter["total_tokens"] = meter["input_tokens"] + meter["output_tokens"]
    peak = "max_input_tokens_per_metered_unit"
    meter[peak] = max(meter.get(peak, 0), counts["input_tokens"])

    def optional(name, value, ok):
        if ok and (meter["metered_requests"] == 1 or name in meter):
            meter[name] = meter.get(name, 0) + value
        else:
            meter.pop(name, None)

    reasoning = usage.get("reasoning")
    optional("reasoning_tokens", reasoning, valid(reasoning) and reasoning <= counts["output_tokens"])
    written = usage.get("cache_write_tokens")
    w30, w12 = usage.get("cache_write_30m_tokens"), usage.get("cache_write_12h_tokens")
    known = valid(cached) and valid(written) and written <= counts["input_tokens"] - cached
    split = known and valid(w30) and valid(w12) and w30 + w12 == written
    optional("cache_write_tokens", written, known)
    optional("cache_write_30m_tokens", w30, split)
    optional("cache_write_12h_tokens", w12, split)


def snapshot(meter):
    if meter["requests"] == meter["metered_requests"]:
        return dict(meter)
    return {k: v for k, v in meter.items() if k in (
        "requests", "metered_requests", "input_tokens", "output_tokens", "cached_input_tokens", "total_tokens")}


def task_instruction_from_job(job):
    instruction = job.get("task_instruction")
    digest = job.get("task_instruction_sha256")
    if (not isinstance(instruction, str) or not instruction.strip()
            or hashlib.sha256(instruction.encode("utf-8")).hexdigest() != digest):
        raise Stop("Canonical task instruction or SHA-256 missing or mismatched")
    return instruction


def main(*, wrap_handles=None):
    job=json.load(sys.stdin)
    if job.get("harness")!="simple-agent" or job.get("model") not in MODELS or job.get("effort")!="medium":
        raise Stop("Expected Simple Luna/Sol/Astra with medium reasoning")
    task_instruction = task_instruction_from_job(job)
    session_log=SessionLog() if os.environ.get('MEMEBENCH_HARBOR')=='1' else None
    if session_log:session_log.append('task_instruction',harness=job['harness'],model=job['model'],effort=job['effort'],text=task_instruction,sha256=job['task_instruction_sha256'],version=job.get('task_instruction_version'),query_retention='temporary ZeroShot query files; path and audit hash retained, file may be cleaned')
    mode=os.environ.get("MEMEBENCH_SIMPLE_AUTH", "oauth")
    if mode not in ("oauth", "api-key"):
        raise Stop("Expected MEMEBENCH_SIMPLE_AUTH=oauth or api-key")
    step5=job["model"]=="step-5"
    if step5 and mode!="api-key":raise Stop("Step-5 requires its configured API-key route")
    key=os.environ.get("OPENAI_API_KEY") if mode == "api-key" and not step5 else None
    if mode == "api-key" and not step5 and (not key or not key.startswith("sk-") or len(key)<=3 or any(c.isspace() for c in key)):
        raise Stop("API-key mode requires OPENAI_API_KEY")
    if job["model"] in ("gpt-6.3-astra","gpt-6.1-terra") and mode!="oauth":
        raise Stop("This model requires Codex subscription OAuth")
    auth_result={"auth_mode": "api_key" if mode == "api-key" else "subscription_oauth"}
    # Keep the explicitly selected key only in the trusted provider subprocess.
    # Evidence MCP inherits the scrubbed environment, never this credential.
    for secret_name in ("OPENAI_API_KEY","CODEX_API_KEY","STEP5_API_KEY","ANTHROPIC_API_KEY"):
        os.environ.pop(secret_name,None)
    strict = job.get("strict_tool_arguments", False)
    protocol_result = {"strict_tool_arguments": True} if strict else {}
    trace=LocalTrace(ROOT,job["local_trace"]) if "local_trace" in job else None
    trace_emit(trace,"adapter_start",strict_tool_arguments=strict)
    case_timeout_seconds=int(job.get("case_timeout_seconds",300))
    deadline=time.monotonic()+case_timeout_seconds
    meter={"requests":0,"metered_requests":0}
    meter["context_compactions"]=0
    checkpoint={"phase":"mcp_setup","role":None}
    lock=threading.Lock()
    from uuid import uuid4
    sessions={}
    provider_blocked=False
    def send(body):
        nonlocal provider_blocked
        budget=body.pop("_simple_context_budget",None)
        role = body_role(body)
        with lock:
            checkpoint["phase"]="provider_prepare"
            if os.environ.get("MEMEBENCH_HARBOR")=="1" and observed_block():raise Stop("provider_blocked")
            remaining=int((deadline-time.monotonic())*1000)
            if remaining<=0:raise CaseTimeout("Case deadline exceeded")
            if role == "parent" and task_instruction is not None:
                actual = hashlib.sha256(body["instructions"].encode("utf-8")).hexdigest()
                if actual != job["task_instruction_sha256"]:
                    raise Stop("Parent task instruction changed before transport")
                protocol_result["task_instruction_sha256"] = actual
                version = job.get("task_instruction_version")
                if isinstance(version, str) and version:
                    protocol_result["task_instruction_version"] = version
            env=dict(os.environ,MEMEBENCH_CASE_REMAINING_MS=str(remaining),MEMEBENCH_SIMPLE_AUTH=mode)
            env["MEMEBENCH_SESSION_ID"]=sessions.setdefault(role,uuid4().hex)
            if key is not None:
                env["OPENAI_API_KEY"]=key
            meter["requests"]+=1
            checkpoint["role"]=role
            checkpoint["phase"]="provider_request"
        try:
            cp=subprocess.run([os.environ.get("NODE", "node"),str(HERE/"transport.mjs"),"simple_agent",role],
                input=json.dumps({"body":body,"budget":budget} ,allow_nan=False),text=True,capture_output=True,env=env,
                timeout=remaining/1000)
        except subprocess.TimeoutExpired:
            raise CaseTimeout("Case deadline exceeded") from None
        if cp.returncode:
            # Only the trusted transport child's actual terminal diagnostic can
            # mark this attempt blocked. The meter alone is a stop latch, not a
            # participant outcome: local analysis could write a bogus record.
            for line in cp.stderr.splitlines()[-16:]:
                try:note=json.loads(line)
                except (TypeError,ValueError):continue
                if (isinstance(note,dict) and note.get("event")=="simple_provider_diagnostic"
                        and note.get("failure")=="provider_blocked" and note.get("http_status") in (200,400,403)
                        and type(note.get("attempt_count")) is int and note["attempt_count"]>0):
                    with lock:provider_blocked=True
            print(cp.stderr.strip(), file=sys.stderr)
            raise Stop("Simple provider transport did not complete")
        with lock:
            checkpoint["phase"]="provider_decode"
            result=json.loads(cp.stdout)
            if result.get("auth_mode") != auth_result["auth_mode"]:
                raise Stop("Provider auth mode mismatch")
            checkpoint["phase"]="provider_usage"
            if "summary_usage" in result:
                meter["requests"]+=1
                meter["context_compactions"]+=1
                record_usage(meter,result["summary_usage"],allow_missing_cache=step5)
            # HTTP attempts include transient rejected requests; only genuine
            # measured terminal usage contributes any tokens.
            turns=2 if "summary_usage" in result else 1
            meter["requests"]+=max(0,result.get("provider_attempts",turns)-turns)
            record_usage(meter,result["usage"],allow_missing_cache=step5)
            trace_emit(trace,"provider_usage",role=role,usage=snapshot(meter))
            checkpoint["phase"]="provider_output"
            output=result["output"]
            checkpoint["phase"]="agent_consume_output"
        return TrackedTurn(output,result.get("context_budget"),result.get("compacted_input"))
    async def decide(handles):
        checkpoint["phase"]="agent_loop"
        if wrap_handles is not None:
            handles = wrap_handles(handles)
        result=await run_parent(handles,model=job["model"],effort="medium",auth_mode=mode,send=send,
                                strict_tool_arguments=strict,trace=trace,case_timeout_seconds=case_timeout_seconds,
                                task_instruction=task_instruction,track_context=True,session_log=session_log)
        checkpoint["phase"]="mcp_cleanup"
        return result
    log_status='failed'
    try:
        result=with_roles(Path(job["mcp_config"]),tuple(ROLE_TOOLS),ROLE_TOOLS,decide)
        checkpoint["phase"]="adapter_result"
        trace_emit(trace,"case_final",status="answered",follow=result["prediction"],usage=snapshot(meter))
        log_status="answered"
        print(json.dumps({"follow":result["prediction"],"usage":snapshot(meter),**protocol_result,**auth_result}))
    except CaseTimeout:
        log_status='timeout'
        trace_emit(trace,"case_final",status="full_case_timeout",source="adapter",follow=False,usage=snapshot(meter),failure=True)
        print(json.dumps({"status":"timeout","follow":False,"usage":snapshot(meter),**protocol_result,**auth_result}))
    except Exception as exc:
        trace_emit(trace,"case_final",status="error",diagnostic=error_diagnostic(exc,checkpoint),usage=snapshot(meter),failure=True)
        print("Simple OAuth case stopped: "+type(exc).__name__,file=sys.stderr)
        print(json.dumps(error_diagnostic(exc,checkpoint),separators=(",",":")),file=sys.stderr)
        print(json.dumps({"status":"error","follow":None,"usage":snapshot(meter),**model_reply_fields(exc),**protocol_result,**auth_result,
                          **({"reason":"provider_blocked"} if provider_blocked else {})}))
    finally:
        if session_log:session_log.close(log_status)
        if trace is not None:
            trace.close()
            if trace.failed:
                print("Local Simple trace is incomplete.",file=sys.stderr)

if __name__=="__main__":main()
