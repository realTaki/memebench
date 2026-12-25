"""Model/Harness combinations using the existing native subscription route."""
import json
from pathlib import Path

MODELS = json.loads(Path(__file__).with_name("native-models.json").read_text())
HARNESSES = ("simple-agent", "pi-agent-session", "codex-sdk")
TASKS = ("copy_trading_zeroshot", "copy_trading_modeling")


def native_supported(harness, model, effort="medium"):
    return harness in HARNESSES and model in MODELS and effort == "medium"


def profile_path(task, harness, model):
    return Path("benchmarks") / task / f"{harness}+{MODELS[model]['label']}-Medium" / "config.json"
