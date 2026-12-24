"""Native Harbor custom Agent for the three pinned Luna harness runtimes."""
import json
from pathlib import Path
from harbor.agents.base import BaseAgent

class LunaHarness(BaseAgent):
    def __init__(self,*args,harness,**kwargs):
        super().__init__(*args,**kwargs)
        if harness not in ("simple-agent","pi-agent-session","codex-sdk") or self.model_name!="gpt-6-luna":
            raise ValueError("Only exact Luna Medium harnesses accepted")
        self.harness=harness

    @staticmethod
    def name(): return "memebench-luna"

    def version(self): return "1"

    async def setup(self, environment):
        # Preflight only runtime dependency and existing login file. No case or
        # model request until Harbor starts its timed Agent run.
        if self.harness=="codex-sdk":
            result=await environment.exec("HOME=/home/agent python3 -m tasks._harbor.participant outer-check && node --version")
        else:
            auth="/home/agent/.pi/agent/auth.json"
            result=await environment.exec("test -r "+auth+" && node --version && python3 -c 'import mcp'")
        if result.return_code:raise RuntimeError("Prebuilt Agent/runtime or subscription login absent")
        (self.logs_dir/"setup.txt").write_text(result.stdout or "")

    async def run(self, instruction, environment, context):
        result=await environment.exec("HOME=/home/agent python3 -m tasks._harbor.participant "+self.harness,cwd="/opt/memebench")
        (self.logs_dir/"exit-code.txt").write_text(str(result.return_code)+"\n")
        if result.return_code:
            (self.logs_dir/"diagnostic.txt").write_text(((result.stderr or "")+"\n"+(result.stdout or ""))[-2000:])
            raise RuntimeError("Existing harness stopped; see private diagnostic")
        receipt=json.loads(result.stdout)
        (self.logs_dir/"inference.json").write_text(json.dumps(receipt))
        usage=receipt["usage"]
        context.n_input_tokens=usage.get("input_tokens")
        context.n_cache_tokens=usage.get("cached_input_tokens")
        context.n_output_tokens=usage.get("output_tokens")
        context.metadata={"harness":self.harness,"auth_mode":receipt["auth_mode"],"requests":usage.get("requests"),"metered_requests":usage.get("metered_requests"),
                          "outcome":receipt.get("status","answered"),"no_answer_reason":receipt.get("reason")}
