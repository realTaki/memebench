"""Expand one canonical template to a deterministic native Harbor task set."""
from hashlib import sha256
from pathlib import Path
import shutil

COUNT = 200


def prepare(template, destination, ordinals, *, seed=42, size=COUNT, synthetic=False):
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
        manifest.write_text(text)
        compose = target / "environment/docker-compose.yaml"
        yml=compose.read_text()
        for key,value in (("MEME_CASE",i),("MEME_SEED",seed),("MEME_SIZE",size)):
            yml=yml.replace(f"{key}: ${{{key}:?}}",f'{key}: "{value}"')
        compose.write_text(yml)
        hashes = {str(p.relative_to(target)):sha256(p.read_bytes()).hexdigest()
                  for p in sorted(target.rglob("*")) if p.is_file()}
        plan.append({"item": i, "task": name, "timeout_sec": seconds, "sha256": hashes})
    return {"schema": "memebench-harbor-taskset-v1", "synthetic": synthetic,
            "seed": seed, "size": size, "parallel_trials": 1, "attempts": 1, "cases": plan}
