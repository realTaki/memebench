"""Thin paper-experiment entry: only the existing native Harbor benchmark launcher."""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import os
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tasks.input_releases import DATASET, VERSION, TASK_DATASET

HERE = Path(__file__).resolve().parent
QUESTIONS = {
    "Q1-mcp-ablation": ("full", "no-name-symbol", "no-comments", "no-derived-finance", "no-basic-metadata"),
    "Q2-harness-comparison": ("simple-agent", "pi-agent-session", "codex-sdk"),
    "Q3-model-comparison": ("luna", "sol", "astra"),
}

# The task's reusable launcher still accepts arbitrary sizes. Paper contrasts
# pin the owner's current, separate cohort rather than the old N200 Modeling
# jobs. The roster document itself embeds a source commit, so only its ordered
# identity and cutoff are stable across otherwise equivalent native runs.
MODELING_N = 500
MODELING_FIT_SECONDS = 1800
MODELING_LIVE_SECONDS = 30 * MODELING_N
MODELING_PROMPT_SHA = "267b6ba7667fe6e4fbcba33d0fca3e0c63c7afd3033683e027bacdfc1672f4f8"
MODELING_ORDERED_SHA = "838d3bfd6e380f1379152c2a9aa3c8d6a2a74a581809311f6f5fc67f5a5876a5"
MODELING_CUTOFF = "2024-10-17T14:43:57.963000+00:00"
MODELING_DATASET_VERSION = 2
MODELING_V2_RECEIPT_PATH = "docs/kaggle-task-metadata-v2/verification.json"
MODELING_SIGNAL_POLICY = "launch-tx-initial-metadata-before-signal-v1"
MODELING_SIGNAL_PROOF_SHA = "4f367588460616b7f276da68ecbbdaa1fe8e46c8b282a2bd050093b1d97d7699"
# Official V2 readback and actual server-only native admission, 2026-12-25.
MODELING_MIN_SOURCE = "eb9d40ba230a145dbc68583b16a49c53f34d23f5"
MODELING_RELEASE_QUALIFIED = True

def main(question, argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("arm", choices=QUESTIONS[question])
    p.add_argument("--task", choices=("copy_trading_zeroshot", "copy_trading_modeling"), default="copy_trading_zeroshot",
                   help="Separate native task mode; never pool the two rosters")
    p.add_argument("--shared", type=Path, required=True, help="Existing read-only V1 shared-data directory")
    p.add_argument("--examples", type=Path, required=True, help="Exact task-data release directory (V1 ZeroShot, V2 Modeling)")
    p.add_argument("--jobs-dir", type=Path, help="Private native Harbor receipts (defaults to canonical processing/harbor-jobs)")
    p.add_argument("--dry-run", action="store_true", help="Verify native roster and descriptors without starting a trial or model")
    p.add_argument("--qualify-server-roster", action="store_true",
                   help="With --dry-run, qualify actual server-owned roster admission; no Agent trial/model")
    a = p.parse_args(argv)
    if a.qualify_server_roster and not a.dry_run:
        p.error("--qualify-server-roster requires --dry-run")
    modeling = a.task == "copy_trading_modeling"
    folder = HERE / question / a.arm
    cfg = json.loads((folder / "modeling" / "config.json" if modeling else folder / "config.json").read_text())
    if cfg["arm"] != a.arm or cfg["orchestrator"] != "harbor":
        p.error("The registered experiment must use its native Harbor profile.")
    # N500 descriptor qualification is useful before exact evidence/source
    # release. Do not launch a real restricted experiment before native qualification.
    if modeling:
        if cfg["readiness"] == "native-modeling-n500-pending-evidence":
            if not a.dry_run:
                p.error("Current N500 Modeling experiment awaits exact evidence/source qualification.")
        elif cfg["readiness"] != "native-local-qualified":
            p.error("Current N500 Modeling requires an explicitly qualified native profile.")
        if not a.dry_run and not MODELING_RELEASE_QUALIFIED:
            p.error("Current N500 Modeling awaits its qualified local V2 task dataset artifact.")
    elif cfg["readiness"] not in ("native-local-configured","native-local-qualified"):
        p.error("Native experiment profile is not configured; no legacy or substitute fallback")
    protocol = (("local-query-artifact-native-direct-pnl-v6-modeling-dynamic-t", "paper-aligned-copy-pnl-v6-modeling-dynamic-t") if modeling else
                ("local-query-artifact-native-direct-pnl-v5", "paper-aligned-copy-pnl-v5-zeroshot-initial-metadata"))
    if (cfg.get("evaluation_protocol"),cfg.get("task_instruction_version")) != protocol:
        p.error("Experiment profile differs from the current versioned native task")
    expected_task_version = MODELING_DATASET_VERSION if modeling else 1
    examples = a.examples.resolve(strict=True)
    expected_dataset = {"ref": DATASET, "version": VERSION,
                        "task": {"ref": TASK_DATASET, "version": expected_task_version}}
    if cfg.get("dataset") != expected_dataset:
        p.error("Experiment profile differs from the registered task-data release.")
    # Delegate actual release validation to the existing native launcher.
    if modeling:
        # V2 embeds the attested per-example metadata; there is no extra
        # proof pack or participant-visible roster.
        if (cfg.get("signal_identity_policy"), cfg.get("signal_metadata_proof_sha256")) != (
                MODELING_SIGNAL_POLICY, MODELING_SIGNAL_PROOF_SHA):
            p.error("Modeling profile differs from the official V2 metadata proof.")
    else:
        proof = ROOT / "datasets/launches/launch_identity_supplement.json"
        if cfg.get("signal_identity_policy") != "launch-tx-initial-metadata-before-signal-v1":
            p.error("Experiment profile differs from the frozen launch-identity policy.")
        if not proof.is_file() or cfg.get("signal_metadata_proof_sha256") != "4970d914091f5c98440f15f846e1f11414a90fcf9ef2821798d373e3a161f891" or sha256(proof.read_bytes()).hexdigest() != cfg["signal_metadata_proof_sha256"]:
            p.error("Experiment profile differs from the frozen initial signal proof.")
    projection = ROOT / ("tasks/copy_trading_modeling/evidence_projection.py" if modeling else "tasks/copy_trading_zeroshot/mcp/evidence_projection.py")
    projection_digest = "b46cc649edc8e5d21759d9ed5b026533d7d751c0a443152a16cecd1ac634d0c9" if modeling else "66092fee3b848af9b48dace8d5802493e4d526abf637d53e3244690f5b40e651"
    if cfg.get("evidence_projection_sha256") != projection_digest or sha256(projection.read_bytes()).hexdigest() != projection_digest:
        p.error("Experiment profile differs from the frozen evidence projection.")
    prompt = ROOT / "tasks" / a.task / "harbor/instruction.md"
    raw=prompt.read_bytes()
    if modeling:
        if cfg.get("task_instruction_template_sha256") != sha256(raw).hexdigest() or cfg.get("history_policy") != "progressive-asof-current-signal-v1" or cfg.get("history_pagination_policy") != "asof-time-ordered-keyset-v1":
            p.error("Modeling must retain the frozen v6 progressive history and template")
        if (cfg.get("ordered_identity_sha256"),cfg.get("cutoff")) != (MODELING_ORDERED_SHA,MODELING_CUTOFF):
            p.error("Experiment profile differs from the frozen N500 chronological Modeling cohort.")
        raw=raw.decode().replace("{{SEED}}","42").replace("{{SIZE}}",str(MODELING_N)).replace("{{FIT_SECONDS}}",str(MODELING_FIT_SECONDS)).replace("{{LIVE_SECONDS}}",str(MODELING_LIVE_SECONDS)).encode()
    prompt_digest = sha256(raw).hexdigest()
    pinned_prompt = MODELING_PROMPT_SHA if modeling else "0e1c13073630b40771a4c1a2c69f49a6a7363e99f1a26b85c1f1a75b3e01969b"
    if cfg.get("task_instruction_sha256") != prompt_digest or prompt_digest != pinned_prompt:
        p.error("Experiment profile differs from the frozen native task instruction.")
    entry = (ROOT / cfg["benchmark_config"]).resolve(strict=True)
    if entry.parent.parent != ROOT / "benchmarks" / a.task or cfg.get("task", "copy_trading_zeroshot") != a.task:
        p.error("Experiment must reuse a named canonical benchmark profile for the selected task.")
    benchmark = json.loads(entry.read_text())
    if (benchmark["harness"], benchmark["model"], benchmark.get("reasoning_effort")) != (
            cfg["harness"], cfg["model"], cfg["reasoning_effort"]):
        p.error("Registered harness, model or reasoning effort differs from the benchmark configuration.")
    budget = (cfg.get("fit_seconds"),cfg.get("shared_live_seconds")) if modeling else (cfg.get("case_timeout_seconds"),)
    official_count = MODELING_N if modeling else 200
    if (cfg["seed"],cfg["count"],cfg["paper_only"]) != (42,official_count,True) or budget != ((MODELING_FIT_SECONDS,MODELING_LIVE_SECONDS) if modeling else (300,)):
        p.error(f"Question-specific comparison requires the fixed {official_count}-case paper roster and that task’s native time budget.")
    cmd = [sys.executable, str(ROOT / "tasks/_harbor/run.py"), "--entry", str(entry),
           "--shared", str(a.shared.resolve(strict=True)), "--examples", str(examples),
           "--examples-version", str(expected_task_version), "--seed", str(cfg["seed"]), "--size", str(cfg["count"]), "--paper-sample"]
    treatment=a.arm if question=="Q1-mcp-ablation" else "full"
    if cfg.get("evidence_projection", "full")!=treatment:p.error("Evidence treatment does not match the registered arm")
    if question=="Q1-mcp-ablation":
        cmd+=["--evidence-projection",treatment]
    if a.jobs_dir is not None:
        cmd += ["--jobs-dir", str(a.jobs_dir.absolute())]
    if a.qualify_server_roster:
        cmd.append("--qualify-server-roster")
    if a.dry_run:
        cmd.append("--dry-run")
    os.execv(cmd[0], cmd)

if __name__ == "__main__":
    if len(sys.argv)<2 or sys.argv[1] not in QUESTIONS:
        raise SystemExit("Use an experiment's per-arm run.sh")
    main(sys.argv[1], sys.argv[2:])
