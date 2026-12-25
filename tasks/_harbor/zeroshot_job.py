"""Expand one canonical template to a deterministic native Harbor task set."""
from hashlib import sha256
from pathlib import Path
import shutil

COUNT = 200


def prepare(template, destination, ordinals, *, seed=42, size=COUNT, synthetic=False, persistent=False, provider=False, agent_image="memebench-agent:local", agent_auth=True, query_files=False,egress=""):
    destination.mkdir(parents=True, exist_ok=True)
    plan = []
    for i in ordinals:
        name = f"case-{i:03d}"
        target = destination / name
        shutil.copytree(template, target)
        manifest = target / "task.toml"
        text = manifest.read_text().replace('name = "memebench/copy-trading-zeroshot"',
                       f'name = "memebench/copy-trading-zeroshot-{i:03d}"')
        # Only the invented timeout control deliberately shortens the clock.
        seconds = 8 if synthetic and i == 3 else 300
        text = text.replace("timeout_sec = 300.0", f"timeout_sec = {seconds}.0", 1)
        text=text.replace('docker_image = "memebench-agent:local"',f'docker_image = "{agent_image}"')
        if provider:
            text=text.replace('artifacts = [{source="/evidence/result.json",service="mcp-server"}]',
              'artifacts = [{source="/evidence/result.json",service="mcp-server"},{source="/tmp/memebench-provider.jsonl",destination="evidence/provider.jsonl",service="main"}]')
        if query_files:
            text=text.replace('{source="/tmp/memebench-provider.jsonl",destination="evidence/provider.jsonl",service="main"}]','{source="/tmp/memebench-provider.jsonl",destination="evidence/provider.jsonl",service="main"},{source="/evidence/query-audit.jsonl",service="mcp-server"},{source="/evidence/query-events.jsonl",service="mcp-server"},{source="/tmp/memebench-native-tools.jsonl",destination="agent/native-tools.jsonl",service="main"}]')
        manifest.write_text(text)
        compose = target / "environment/docker-compose.yaml"
        yml=compose.read_text()
        for key,value in (("MEME_CASE",i),("MEME_SEED",seed),("MEME_SIZE",size)):
            yml=yml.replace(f"{key}: ${{{key}:?}}",f'{key}: "{value}"')
        if persistent:
            yml="""services:
  main:
    init: true
    stop_grace_period: 1s
    logging:
      driver: json-file
      options:
        max-size: "8m"
        max-file: "2"
    cpus: 1.0
    mem_limit: 6g
    memswap_limit: 6g
    pull_policy: never
    networks: [evidence]
"""
            yml+=egress
            if query_files:
                yml+=f'''    volumes:
      - type: bind
        source: ${{MEME_QUERY_ROOT:?}}/{name}
        target: /query
        read_only: true
        bind: {{"create_host_path": false}}
'''
            if provider and agent_auth:
                if not query_files:yml+="    volumes:\n"
                yml+=f"""      - type: bind
        source: ${{MEME_AUTH_FILE:?}}
        target: /run/memebench/native-auth.json
        read_only: true
        bind: {{"create_host_path": false}}
      - type: bind
        source: ${{MEME_AGENT_TELEMETRY:?}}/{name}/provider.jsonl
        target: /tmp/memebench-provider.jsonl
        bind: {{"create_host_path": false}}
      - type: bind
        source: ${{MEME_AGENT_TELEMETRY:?}}/{name}/native-tools.jsonl
        target: /tmp/memebench-native-tools.jsonl
        bind: {{"create_host_path": false}}
      - type: bind
        source: ${{MEME_AGENT_TELEMETRY:?}}/{name}/session.jsonl
        target: /tmp/memebench-session.jsonl
        bind: {{"create_host_path": false}}
      - type: bind
        source: ${{MEME_AGENT_TELEMETRY:?}}/{name}/session-files
        target: /tmp/memebench-session-files
        bind: {{"create_host_path": false}}
"""
            yml+="""networks:
  evidence:
    external: true
    name: ${MEME_EVIDENCE_NETWORK:?}
"""
        compose.write_text(yml)
        hashes = {str(p.relative_to(target)):sha256(p.read_bytes()).hexdigest()
                  for p in sorted(target.rglob("*")) if p.is_file()}
        plan.append({"item": i, "task": name, "timeout_sec": seconds, "sha256": hashes})
    return {"schema": "memebench-harbor-taskset-v1", "synthetic": synthetic,
            "seed": seed, "size": size, "parallel_trials": 1, "attempts": 1, "cases": plan}
