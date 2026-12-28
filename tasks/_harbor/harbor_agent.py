"""Native Harbor custom Agent for the three pinned Luna harness runtimes."""
import json
from hashlib import sha256
import shlex
from pathlib import Path
from harbor.agents.base import BaseAgent
from tasks._harbor.native_profile import native_supported,expected_auth_mode

# Docker Harbor merges stderr into stdout. A failing native Modeling process
# can emit both a diagnostic JSON line and a failed receipt; the whole stream
# is then not a JSON object. Parse bounded, known fields only on the existing
# failed path; never expose raw command output or accept a partial receipt.
_MODELING_REASONS = {
    "mcp_transport_closed","mcp_transport_error","evaluator_status_error","invalid_evaluator_status",
    "invalid_task_instruction","invalid_modeling_inventory","evaluator_size_mismatch","evaluator_incomplete",
    "provider_terminal_failure","provider_blocked","provider_catalog_missing","native_pi_oauth_missing","sdk_turn_failed",
    "pi_turn_failed","unexpected_provider_endpoint","native_harness_error",
}
_MODELING_STAGES = {
    "connect","initialize","list_tools","read_request","decode_request","call_tool","serialize_result","close",
    "read_response","decode_response","inventory","write_request","response_id_mismatch","bridge_reported_error",
    "evaluator_status","decode_status","validate_status",
}
_MODELING_KINDS = {
    "ReadError","WriteError","ConnectError","CloseError","RemoteProtocolError","LocalProtocolError",
    "ReadTimeout","WriteTimeout","ConnectTimeout","PoolTimeout","HTTPStatusError","HTTPError","McpError",
    "MCPError","EndOfStream","BrokenResourceError","ClosedResourceError","BrokenPipeError","ConnectionResetError",
    "ConnectionError","TimeoutError","JSONDecodeError","ValidationError","TypeError","ValueError","KeyError",
    "RuntimeError","OSError","ExceptionGroup","Error","SyntaxError","RangeError","AbortError","other",
}
_MODELING_PIPE_CODES = {"EPIPE","ECONNRESET","ERR_STREAM_DESTROYED","ERR_STREAM_PREMATURE_CLOSE","ENOENT","EACCES"}
_MODELING_TOOLS = {"history_catalog","history_query","session_status","current_signal","submit_follow","seal_fit",
                   "token_market_summary","token_ohlcv"}


def _modeling_enum(value, allowed):
    return value if isinstance(value,str) and value in allowed else None


def _modeling_fault(value):
    if not isinstance(value,dict):return None
    kinds=value.get("exception_kinds")
    return {"stage":_modeling_enum(value.get("stage"),_MODELING_STAGES),
            **({"bridge_stage":_modeling_enum(value.get("bridge_stage"),_MODELING_STAGES)} if "bridge_stage" in value else {}),
            **({"exception_kinds":[_modeling_enum(k,_MODELING_KINDS) or "other" for k in kinds[:8]]} if isinstance(kinds,list) else {}),
            **{key:_modeling_enum(value.get(key),allowed) for key,allowed in
               (("exception_kind",_MODELING_KINDS),("pipe_error",_MODELING_PIPE_CODES),("tool",_MODELING_TOOLS)) if key in value},
            **{key:value[key] for key in ("request_number","child_exit_code") if type(value.get(key)) is int and -255<=value[key]<=2**31-1}}


_MODELING_RECOVERED_CONNECTION_KINDS = {
    "ReadError","WriteError","ConnectError","CloseError","RemoteProtocolError",
    "ReadTimeout","WriteTimeout","ConnectTimeout","EndOfStream","BrokenResourceError",
    "ClosedResourceError","BrokenPipeError","ConnectionResetError","ConnectionError",
}


def modeling_completion_receipt(result, harness, size, instruction_version, instruction_sha256):
    """Harbor's merged stderr may precede one genuine successful final receipt.

    Preserve ordinary JSON behavior. On the merged path allow only the exact
    typed bridge disconnection diagnostic and one last complete, identity-
    matching receipt; reject failed, ambiguous and arbitrary output.
    """
    if result.return_code:return {}
    try:receipt=json.loads(result.stdout or "{}")
    except (TypeError,ValueError):
        stream=result.stdout or ""
        if len(stream)>65536:return {}
        lines=stream.splitlines()
        if not 2<=len(lines)<=32 or any(not line or len(line)>16384 for line in lines):return {}
        try:rows=[json.loads(line) for line in lines]
        except (TypeError,ValueError):return {}
        if not all(isinstance(row,dict) for row in rows):return {}
        for row in rows[:-1]:
            fault=row.get("fault")
            if (set(row)!={"event","fault"} or row.get("event")!="modeling_bridge_error"
                    or not isinstance(fault,dict) or set(fault)!={"stage","exception_kinds"}
                    or fault.get("stage")!="call_tool"
                    or not isinstance(fault.get("exception_kinds"),list)
                    or not 1<=len(fault["exception_kinds"])<=8
                    or not all(isinstance(k,str) and k in _MODELING_RECOVERED_CONNECTION_KINDS for k in fault["exception_kinds"])):
                return {}
        receipt=rows[-1]
        log=receipt.get("session_log")
        if (receipt.get("harness")!=harness or receipt.get("status") not in ("complete","completed")
                or type(receipt.get("submitted")) is not int or receipt["submitted"]!=size
                or receipt.get("task_instruction_version")!=instruction_version
                or receipt.get("task_instruction_sha256")!=instruction_sha256
                or not isinstance(log,dict) or log.get("complete") is not True
                or type(log.get("events")) is not int or log["events"]<=0):
            return {}
    return receipt if isinstance(receipt,dict) else {}


def modeling_failure_diagnostic(result, harness):
    rows=[]
    for stream in (result.stdout,result.stderr):
        for line in (stream or "")[-16384:].splitlines()[-24:]:
            if len(line)>4096:continue
            try:raw=json.loads(line)
            except (ValueError,TypeError):continue
            if not isinstance(raw,dict):continue
            event=raw.get("event")
            if event=="modeling_bridge_error":
                row={"event":event,"fault":_modeling_fault(raw.get("fault"))}
            elif raw.get("harness")==harness and (event=="modeling_native_error" or raw.get("status")=="failed"):
                row={"event":"modeling_native_error" if event=="modeling_native_error" else "modeling_failed_receipt",
                     "reason":_modeling_enum(raw.get("reason"),_MODELING_REASONS),
                     "exception_kind":_modeling_enum(raw.get("exception_kind"),_MODELING_KINDS),
                     "fault":_modeling_fault(raw.get("fault"))}
                usage=raw.get("usage")
                if isinstance(usage,dict):
                    row["usage"]={key:usage[key] for key in ("requests","metered_requests","input_tokens","output_tokens","cached_input_tokens")
                                  if key in usage and (usage[key] is None or type(usage[key]) is int and 0<=usage[key]<=2**53-1)}
            else:continue
            if row not in rows:rows.append(row)
    return {"event":"modeling_harbor_failure","harness":harness,"exit_code":result.return_code,
            "stdout_present":bool(result.stdout),"stderr_present":bool(result.stderr),
            "diagnostics":rows[-4:],"reason":"structured_adapter_error" if rows else "no_structured_adapter_error"}


class LunaHarness(BaseAgent):
    def __init__(self,*args,harness,runtime_auth_file,task_instruction_version,task_instruction_sha256,**kwargs):
        super().__init__(*args,**kwargs)
        if not native_supported(harness,self.model_name):
            raise ValueError("Expected an exact native model and harness")
        self.harness=harness
        self.runtime_auth_file=runtime_auth_file
        self.task_instruction_version=task_instruction_version
        self.task_instruction_sha256=task_instruction_sha256

    @staticmethod
    def name(): return "memebench-luna"

    def version(self): return "2"

    async def setup(self, environment):
        # Preflight only runtime dependency and existing login file. No case or
        # model request until Harbor starts its timed Agent run.
        import shlex
        result=await environment.exec("HOME=/home/agent python3 -m tasks._harbor.participant prepare-auth "+shlex.quote(self.runtime_auth_file)+" && node --version")
        if result.return_code:raise RuntimeError("Prebuilt Agent/runtime or subscription login absent")
        (self.logs_dir/"setup.txt").write_text(result.stdout or "")

    def instruction_job(self,instruction):
        # Harbor is the authoritative message source. Preserve the exact UTF-8
        # task block, not an adapter-selected prompt or stale duplicate.
        digest=sha256(instruction.encode("utf-8")).hexdigest()
        if digest!=self.task_instruction_sha256:
            raise ValueError("Native Harbor task instruction differs from the pinned version")
        record={"task_instruction_version":self.task_instruction_version,"task_instruction_sha256":digest}
        (self.logs_dir/"task-instruction.json").write_text(json.dumps(record)+"\n")
        return {**record,"task_instruction":instruction}

    def verify_consumed_instruction(self,receipt):
        if receipt.get("task_instruction_sha256")!=self.task_instruction_sha256:
            raise ValueError("Adapter did not confirm the pinned first task block")

    async def run(self, instruction, environment, context):
        job={**self.instruction_job(instruction),"model":self.model_name,"effort":"medium"}
        command="printf '%s' "+shlex.quote(json.dumps(job))+" | HOME=/home/agent python3 -m tasks._harbor.participant "+self.harness
        result=await environment.exec(command,cwd="/opt/memebench")
        (self.logs_dir/"exit-code.txt").write_text(str(result.return_code)+"\n")
        if result.return_code:
            (self.logs_dir/"diagnostic.txt").write_text(((result.stderr or "")+"\n"+(result.stdout or ""))[-2000:])
            raise RuntimeError("Existing harness stopped; see private diagnostic")
        receipt=json.loads(result.stdout)
        if receipt.get("status","answered")=="answered" or receipt.get("reason")=="provider_blocked":self.verify_consumed_instruction(receipt)
        (self.logs_dir/"inference.json").write_text(json.dumps(receipt))
        usage=receipt["usage"]
        context.n_input_tokens=usage.get("input_tokens")
        context.n_cache_tokens=usage.get("cached_input_tokens")
        context.n_output_tokens=usage.get("output_tokens")
        context.metadata={"harness":self.harness,"auth_mode":receipt["auth_mode"],"requests":usage.get("requests"),"metered_requests":usage.get("metered_requests"),
                          "outcome":receipt.get("status","answered"),"no_answer_reason":receipt.get("reason")}


class LunaModelingHarness(LunaHarness):
    """One native harness session for the full seeded fit/live Harbor trial."""
    def __init__(self,*args,harness,seed,size,**kwargs):
        super().__init__(*args,harness=harness,**kwargs)
        self.seed,self.size=seed,size

    @staticmethod
    def name(): return "memebench-luna-modeling"

    async def run(self, instruction, environment, context):
        job={**self.instruction_job(instruction),"harness":self.harness,"model":self.model_name,"effort":"medium","seed":self.seed,"size":self.size,
             "fit_seconds":1800,"shared_live_seconds":30*self.size,"mcp_url":"http://mcp-server:8000/mcp"}
        # One process and native model context over both phases. Model tools
        # submit their own decisions directly to the trusted MCP service.
        command="printf '%s' "+shlex.quote(json.dumps(job))+" | HOME=/home/agent MEMEBENCH_HARBOR=1 node /opt/memebench/tasks/copy_trading_modeling/agent/run.mjs"
        result=await environment.exec(command,cwd="/work")
        (self.logs_dir/"exit-code.txt").write_text(str(result.return_code)+"\n")
        receipt=modeling_completion_receipt(result,self.harness,self.size,
            self.task_instruction_version,self.task_instruction_sha256)
        # Adapter stdout/stderr are redacted structural diagnostics; actual
        # provider usage is observed by the native benchmark adapter.
        if result.return_code or receipt.get("status") not in ("complete","completed"):
            (self.logs_dir/"diagnostic.txt").write_text(json.dumps(modeling_failure_diagnostic(result,self.harness))+"\n")
            raise RuntimeError("Modeling harness stopped; see private diagnostic and evaluator ledger")
        self.verify_consumed_instruction(receipt)
        if receipt.get("auth_mode")!=expected_auth_mode(self.model_name):
            raise ValueError("Native Modeling authentication receipt differs from the model profile")
        (self.logs_dir/"inference.json").write_text(json.dumps(receipt))
        usage=receipt.get("usage") or {}
        context.n_input_tokens=usage.get("input_tokens")
        context.n_cache_tokens=usage.get("cached_input_tokens")
        context.n_output_tokens=usage.get("output_tokens")
        context.metadata={"harness":self.harness,"auth_mode":receipt.get("auth_mode"),"seed":self.seed,"size":self.size,
                          "outcome":receipt.get("status")}
