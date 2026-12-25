"""Model/Harness combinations using the existing native subscription route."""
import json
from pathlib import Path
from urllib.parse import urlsplit

MODELS = json.loads(Path(__file__).with_name("native-models.json").read_text())
HARNESSES = ("simple-agent", "pi-agent-session", "codex-sdk")
TASKS = ("copy_trading_zeroshot", "copy_trading_modeling")


def native_supported(harness, model, effort="medium"):
    return harness in HARNESSES and model in MODELS and effort == "medium"


def profile_path(task, harness, model):
    return Path("benchmarks") / task / f"{harness}+{MODELS[model]['label']}-Medium" / "config.json"


def expected_auth_mode(model):
    return "api_key" if model == "step-5" else "subscription_oauth"


def validate_native_auth(profile):
    expected = expected_auth_mode(profile["model"])
    if profile.get("auth_mode", "subscription_oauth") != expected:
        raise ValueError("Model authentication differs from its profile")
    if expected == "api_key":
        endpoint = urlsplit(profile["provider_base_url"])
        if (profile.get("provider") != "stepfun:external-responses" or endpoint.scheme != "https"
                or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment
                or profile["provider_hosts"] != [endpoint.hostname]
                or profile["provider_base_url"].endswith("/")):
            raise ValueError("Invalid Step-5 configured provider endpoint")
    return expected
