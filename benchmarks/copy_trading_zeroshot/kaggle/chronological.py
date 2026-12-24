"""Materialize a fixed-seed/count native Harbor multi-step task.

This is the separately labelled chronological shared-environment variant, not
the fresh-container ZeroShot result. All rosters and scores remain in the MCP
sidecar. Kaggle still must admit the generated source and pinned asset mounts.
"""
import argparse
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2] if BASE.name == "kaggle" else Path.cwd()
EVIDENCE = Path("/evidence")
ROSTER = Path("/input/roster")
QUERY = Path("/query-shared")


def chronological(rows):
    """Return original 1-based ordinals, never change sampled membership."""
    pairs = sorted(((datetime.fromisoformat(s["first_buy_timestamp"]),
                     s["first_buy_block_id"], i)
                    for i, s in enumerate(rows, 1)))
    if not all(a[0] < b[0] and a[1] < b[1] for a, b in zip(pairs, pairs[1:])):
        raise ValueError("Simultaneous/out-of-order blocks: strict chronological no-lookahead cannot be certified for this roster; preserve membership and use independent trials.")
    return [p[2] for p in pairs]


def prepare():
    from tasks.copy_trading_zeroshot import CopyTrading
    from tasks.copy_trading_zeroshot.harbor_batch import preflight
    from tasks.copy_trading_zeroshot.queue import task_queue
    shared, examples = Path("/input/shared"), Path("/input/examples")
    seed, size = int(os.environ["MEME_SEED"]), int(os.environ["MEME_SIZE"])
    paper = os.environ["MEME_PAPER_SAMPLE"] == "1"
    doc = preflight(shared, examples, os.environ["MEME_CODE_COMMIT"], seed, size, paper)
    task = CopyTrading.from_dataset(shared, task_dataset=examples)
    rows = task_queue(task, seed=seed, count=size, paper_only=paper)
    assert [s["sample_id"] for s in rows] == [c["sample_id"] for c in doc["cases"]]
    order = chronological(rows)
    ROSTER.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    (ROSTER/"roster.json").write_bytes(raw)
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE/"steps").mkdir(exist_ok=True)
    (EVIDENCE/"chronological.json").write_text(json.dumps({"queue_sha256":doc["queue_sha256"],"order":order}))
    Path("/queries").mkdir(exist_ok=True)
    for ordinal in order:
        (Path("/queries")/f"case-{ordinal:03d}").symlink_to(QUERY, target_is_directory=True)
    print(sha256(raw).hexdigest())


def step_name(step):
    return f"step-{step:03d}"


def order():
    return json.loads((EVIDENCE/"chronological.json").read_text())["order"]


def activate(step):
    subprocess.run(["python","tasks/_harbor/serve.py","activate",str(order()[step-1]),step_name(step)],check=True)


def initial():
    # PID 1 is the unchanged persistent server after the shell exec.
    for _ in range(240):
        try:
            urllib.request.urlopen("http://localhost:8000/health",timeout=1).close()
            break
        except OSError:
            time.sleep(.25)
    else:
        raise RuntimeError("MCP server did not start")
    activate(1)


def collect(step):
    """Trusted Harbor collect hook: grade current sealed decision, retain only
    sidecar receipts; activate next step after submission, never via Agent tool."""
    name = step_name(step)
    subprocess.run(["python","tasks/_harbor/serve.py","collect",name],check=True)
    record = json.loads((EVIDENCE/"result.json").read_text())
    assert record["item"] == order()[step-1]
    previous = [json.loads((EVIDENCE/"steps"/f"{step_name(i)}.json").read_text())
                for i in range(1,step)]
    submitted = record["status"] == "submitted"
    pnl = record["metrics"]["realized_pnl_usd"] if submitted else 0.0
    total = (previous[-1]["cohort_pnl_usd"] if previous else 0.0) + pnl
    done = (previous[-1]["scored_cases"] if previous else 0) + int(submitted)
    receipt = {"step":step,"item":record["item"],"step_submitted":int(submitted),
               "cohort_pnl_usd":total,"scored_cases":done,
               "cohort_complete":int(done==len(order()))}
    (EVIDENCE/"steps"/f"{name}.json").write_text(json.dumps(receipt))
    if submitted and step < len(order()):
        for path in QUERY.iterdir():
            if path.is_file() or path.is_symlink():
                path.unlink()
        activate(step+1)


VERIFIER = """#!/bin/sh
set -eu
python - <<'VERIFY'
import json, os
from pathlib import Path
r=json.loads((Path('/evidence/steps')/(os.environ['MEME_STEP']+'.json')).read_text())
reward = {k:r[k] for k in ('step_submitted','cohort_pnl_usd','scored_cases','cohort_complete')}
Path('/logs/verifier/reward.json').write_text(json.dumps(reward))
VERIFY
"""

MAIN_DOCKER = """FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends bash curl git ca-certificates && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir mcp==1.30.0 pyarrow==26.0.1 Pillow numpy==2.5.5 pandas==3.1.2 scikit-learn==1.8.0 \
 && useradd -m agent && mkdir /work && chown agent:agent /work
WORKDIR /work
"""


def materialize(destination, seed, size, paper):
    import tomllib
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    destination.mkdir(parents=True)
    env=destination/"environment"; env.mkdir()
    mcp=env/"mcp"; mcp.mkdir()
    # Copy tracked source exclusively, not any data, private auth or logs.
    names=subprocess.check_output(["git","ls-tree","-r","--name-only","-z",commit,"--","tasks/copy_trading_zeroshot",
                "tasks/input_releases.py","kaggle-kit/mount.py",
                "kaggle-kit/compatibility/synthetic_cases.py","tasks/_harbor/serve.py",
                "tasks/_harbor/provider.py","tasks/_harbor/Dockerfile","LICENSE"],cwd=ROOT).decode().split("\0")
    for name in names:
        if name and "/harbor/" not in name and (
                name.endswith((".py",".json","requirements-mcp.txt","Dockerfile")) or name=="LICENSE"):
            target=mcp/name; target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(subprocess.check_output(["git","show",f"{commit}:{name}"],cwd=ROOT))
    shutil.copy2(Path(__file__),mcp/"chronological.py")
    shutil.copy2(mcp/"tasks/_harbor/Dockerfile",mcp/"Dockerfile")
    (env/"Dockerfile").write_text(MAIN_DOCKER)
    compose=f"""services:
  main:
    build: .
    cpus: 1.0
    mem_limit: 6g
    memswap_limit: 6g
    depends_on:
      mcp-server:
        condition: service_healthy
    volumes:
      - query:/query:ro
  mcp-server:
    build: ./mcp
    cpus: 2.0
    mem_limit: 8g
    memswap_limit: 8g
    command: ["sh", "-ec", "export MEME_ROSTER_SHA256=$(python chronological.py prepare); python chronological.py initial & exec python tasks/_harbor/serve.py"]
    environment:
      MEME_TASK: copy_trading_zeroshot
      MEME_INPUT_MODE: local-release
      MEME_PERSISTENT: "1"
      MEME_QUERY_ARTIFACTS: "1"
      MEME_SEED: "{seed}"
      MEME_SIZE: "{size}"
      MEME_PAPER_SAMPLE: "{int(paper)}"
      MEME_CODE_COMMIT: "{commit}"
    volumes:
      - /kaggle-assets/memebench:/input/shared:ro
      - /kaggle-assets/memebench-task:/input/examples:ro
      - query:/query-shared
    healthcheck:
      test: ["CMD", "test", "-f", "/evidence/active.json"]
      interval: 2s
      timeout: 4s
      retries: 120
volumes:
  query: {{}}
"""
    (env/"docker-compose.yaml").write_text(compose)
    # Native Harbor step/config, not a custom agent loop.
    source=subprocess.check_output(["git","show",f"{commit}:tasks/copy_trading_zeroshot/harbor/task.toml"],cwd=ROOT,text=True)
    # Task-level collect/artifact hooks differ: each step collects its own receipt.
    source=source.replace('schema_version = "1.1"','schema_version = "1.3"\nmulti_step_reward_strategy = "final"')
    source=source.replace('artifacts = [{source="/evidence/result.json",service="mcp-server"}]\n','')
    source=source.replace('name = "memebench/copy-trading-zeroshot"','name = "memebench/copy-trading-chronological"')
    source=source.replace('[[verifier.collect]]\nservice = "mcp-server"\ncommand = "python tasks/_harbor/serve.py collect"\n','')
    source=source.replace('docker_image = "memebench-mcp:local"\n','')
    source=source.replace('docker_image = "memebench-agent:local"\n','')
    instruction=subprocess.check_output(["git","show",f"{commit}:tasks/copy_trading_zeroshot/harbor/instruction.md"],cwd=ROOT,text=True)
    for i in range(1,size+1):
        name=step_name(i)
        source+=f'''
[[steps]]
name = "{name}"
min_reward = {{step_submitted=1.0}}
artifacts = [{{source="/evidence/steps/{name}.json", service="mcp-server"}}]
[steps.agent]
timeout_sec = 300.0
[steps.verifier]
timeout_sec = 60.0
env = {{MEME_STEP="{name}"}}
[[steps.verifier.collect]]
service = "mcp-server"
command = "python chronological.py collect {i}"
'''
        step=destination/"steps"/name; (step/"tests").mkdir(parents=True)
        (step/"instruction.md").write_text(instruction+"\nThis is a chronological shared-environment trial; finish this case after submitting.\n")
        test=step/"tests"/"test.sh";test.write_text(VERIFIER);test.chmod(0o755)
        # Harbor separate-verifier mode skips test upload; bake the tiny verifier only.
        (step/"tests"/"Dockerfile").write_text("FROM python:3.12-slim\nCOPY test.sh /tests/test.sh\n")
    (destination/"task.toml").write_text(source)
    # Validate native parser before any upload or Docker execution.
    tomllib.loads(source)
    from harbor.models.task.task import Task
    t=Task(destination)
    assert t.has_steps and len(t.config.steps)==size
    assert all(s.agent.timeout_sec==300 for s in t.config.steps)
    print(json.dumps({"seed":seed,"size":size,"native_steps":len(t.config.steps),"commit":commit,"model_calls":0}))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    m=sub.add_parser("materialize");m.add_argument("destination",type=Path);m.add_argument("--seed",type=int,default=42);m.add_argument("--size",type=int,default=200)
    m.add_argument("--paper-sample",action=argparse.BooleanOptionalAction,default=True)
    sub.add_parser("prepare");sub.add_parser("initial")
    c=sub.add_parser("collect");c.add_argument("step",type=int)
    a=p.parse_args()
    if a.command=="prepare":prepare()
    elif a.command=="initial":initial()
    elif a.command=="collect":collect(a.step)
    else:
        if a.size<1:p.error("--size must be positive")
        materialize(a.destination.resolve(),a.seed,a.size,a.paper_sample)
