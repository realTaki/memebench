"""Native Harbor custom Agent for the three pinned Luna harness runtimes."""
import json
from hashlib import sha256
import shlex
from pathlib import Path
from harbor.agents.base import BaseAgent

class LunaHarness(BaseAgent):
    def __init__(self,*args,harness,runtime_auth_file,task_instruction_version,task_instruction_sha256,**kwargs):
        super().__init__(*args,**kwargs)
        if not (self.model_name=="gpt-6-luna" and harness in ("simple-agent","pi-agent-session","codex-sdk")
                or harness=="simple-agent" and self.model_name in ("gpt-6.2-sol","gpt-6.3-astra","gpt-6.1-terra")):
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
        if receipt.get("status","answered")=="answered":self.verify_consumed_instruction(receipt)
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
        if self.model_name!="gpt-6-luna" and not (self.model_name=="gpt-6.1-terra" and harness=="simple-agent"):
            raise ValueError("Modeling uses native Luna Medium or exact Simple Terra Medium")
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
        try:receipt=json.loads(result.stdout or "{}")
        except (TypeError,ValueError):receipt={}
        if not isinstance(receipt,dict):receipt={}
        # Adapter stdout/stderr are redacted structural diagnostics; actual
        # provider usage is observed by the native benchmark adapter.
        if result.return_code or receipt.get("status") not in ("complete","completed"):
            (self.logs_dir/"diagnostic.txt").write_text((result.stderr or "")[-2000:]+"\n"+json.dumps({k:receipt[k] for k in ("status","reason","fault","usage") if k in receipt})[-2000:])
            raise RuntimeError("Modeling harness stopped; see private diagnostic and evaluator ledger")
        self.verify_consumed_instruction(receipt)
        (self.logs_dir/"inference.json").write_text(json.dumps(receipt))
        usage=receipt.get("usage") or {}
        context.n_input_tokens=usage.get("input_tokens")
        context.n_cache_tokens=usage.get("cached_input_tokens")
        context.n_output_tokens=usage.get("output_tokens")
        context.metadata={"harness":self.harness,"auth_mode":receipt.get("auth_mode"),"seed":self.seed,"size":self.size,
                          "outcome":receipt.get("status")}
