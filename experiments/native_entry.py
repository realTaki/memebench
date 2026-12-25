"""Thin paper-experiment entry: only the existing native Harbor benchmark launcher."""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import os
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
QUESTIONS = {
    "Q1-mcp-ablation": ("full", "no-name-symbol", "no-comments", "no-derived-finance", "no-basic-metadata"),
    "Q2-harness-comparison": ("simple-agent", "pi-agent-session", "codex-sdk"),
    "Q3-model-comparison": ("luna", "sol", "astra"),
}

def main(question, argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("arm", choices=QUESTIONS[question])
    p.add_argument("--shared", type=Path, required=True, help="Existing read-only V1 shared-data directory")
    p.add_argument("--examples", type=Path, required=True, help="Existing V1 directory containing examples.parquet")
    p.add_argument("--jobs-dir", type=Path, help="Private native Harbor receipts (defaults to canonical processing/harbor-jobs)")
    p.add_argument("--dry-run", action="store_true", help="Verify native roster and descriptors without starting a trial or model")
    a = p.parse_args(argv)
    cfg = json.loads((HERE / question / a.arm / "config.json").read_text())
    if cfg["arm"] != a.arm or cfg["orchestrator"] != "harbor":
        p.error("The registered experiment must use its native Harbor profile.")
    if cfg["readiness"] not in ("native-local-configured","native-local-qualified"):
        p.error("Native experiment profile is not configured; no legacy or substitute fallback")
    if (cfg.get("evaluation_protocol"),cfg.get("task_instruction_version")) != (
            "local-query-artifact-native-direct-pnl-v4","paper-aligned-copy-pnl-v3"):
        p.error("Experiment profile differs from the current versioned native task")
    prompt = ROOT / "tasks/copy_trading_zeroshot/harbor/instruction.md"
    prompt_digest = sha256(prompt.read_bytes()).hexdigest()
    if cfg.get("task_instruction_sha256") != prompt_digest or prompt_digest != "9abc0f894356551c2bcf61555e8a7b69d2f96affbf868d45f79e5aaa7abed4da":
        p.error("Experiment profile differs from the frozen native task instruction.")
    entry = (ROOT / cfg["benchmark_config"]).resolve(strict=True)
    if entry.parent.parent != ROOT / "benchmarks/copy_trading_zeroshot":
        p.error("Experiment must reuse a named canonical ZeroShot benchmark profile.")
    benchmark = json.loads(entry.read_text())
    if (benchmark["harness"], benchmark["model"], benchmark.get("reasoning_effort")) != (
            cfg["harness"], cfg["model"], cfg["reasoning_effort"]):
        p.error("Registered harness, model or reasoning effort differs from the benchmark configuration.")
    if (cfg["seed"],cfg["count"],cfg["paper_only"],cfg["case_timeout_seconds"]) != (42,200,True,300):
        p.error("Question-specific comparison requires the fixed common 200-case paper roster and 300-second budget.")
    cmd = [sys.executable, str(ROOT / "tasks/_harbor/run.py"), "--entry", str(entry),
           "--shared", str(a.shared.resolve(strict=True)), "--examples", str(a.examples.resolve(strict=True)),
           "--seed", str(cfg["seed"]), "--size", str(cfg["count"]), "--paper-sample"]
    if question=="Q1-mcp-ablation":
        if cfg.get("evidence_projection")!=a.arm:p.error("Ablation projection does not match the registered arm")
        cmd+=["--evidence-projection",a.arm]
    if a.jobs_dir is not None:
        cmd += ["--jobs-dir", str(a.jobs_dir.absolute())]
    if a.dry_run:
        cmd.append("--dry-run")
    os.execv(cmd[0], cmd)

if __name__ == "__main__":
    if len(sys.argv)<2 or sys.argv[1] not in QUESTIONS:
        raise SystemExit("Use an experiment's per-arm run.sh")
    main(sys.argv[1], sys.argv[2:])
