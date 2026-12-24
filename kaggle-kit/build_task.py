"""Export a pinned private Kaggle task: python kaggle-kit/build_task.py task.ipynb [--preflight]."""
import argparse
from base64 import b85encode
import json
import lzma
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
# Include the actual MCP import closure, not a checkout, dataset, logs or secrets.
MODULES = {
    "": "__init__ benchmark inputs prediction queue release score_run task",
    "agent/": "__init__ _coin _timing _wallet contract prompts",
    "mcp/": "__init__ chart_diagnostics schema server",
    "mcp/_data/": (
        "__init__ _history _history_layout _point_in_time _row_index_format _time_history timing_amount_quantity timing_entry_context "
        "token_bump_evidence token_candlestick_chart token_comment_bot token_early_buy_signals "
        "token_gradual_bundle_evidence token_history token_launches token_market_summary token_metadata "
        "token_ohlcv token_replies token_transfers wallet_history wallet_rolling_returns"
    ),
}


def build(*, preflight=False):
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()

    def read(name):
        return subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=ROOT).decode()

    files = ["LICENSE", "kaggle-kit/mount.py", "tasks/download_datasets.py", "tasks/copy_trading_zeroshot/agent/topics.json",
             "tasks/copy_trading_zeroshot/results.schema.json"]
    files.extend(f"tasks/copy_trading_zeroshot/{folder}{module}.py"
                 for folder, modules in MODULES.items() for module in modules.split())
    sources = {name: read(name) for name in files}
    payload = b85encode(lzma.compress(json.dumps(sources, sort_keys=True).encode()))
    cell = read("kaggle-kit/benchmark.py").replace("SOURCE = None", f"SOURCE = {payload!r}")
    if preflight:
        cell = cell.split("\n# %%\n", 1)[0] + (
            "\nsetup(native=False)\npreflight(); print('No model called or score produced.')\n"
        )
    return f"# %%\n# Source: https://github.com/realTaki/memebench/tree/{commit} (Apache-2.0)\n" + cell


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--preflight", action="store_true", help="Verify the pinned paper queue without a model call")
    args = parser.parse_args()
    path = args.output
    if path.suffix not in {".py", ".ipynb"}:
        parser.error("Choose a .py task or .ipynb notebook")
    text = build(preflight=args.preflight)
    if path.suffix == ".ipynb":
        text = json.dumps({
            "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}},
            "cells": [{"cell_type": "code", "id": f"memebench-copy-trading-{i}", "metadata": {}, "outputs": [],
                       "execution_count": None, "source": cell.splitlines(keepends=True)}
                      for i, cell in enumerate(text.removeprefix("# %%\n").split("\n# %%\n"))],
        }, indent=1) + "\n"
    with path.open("x", encoding="utf-8") as out:
        out.write(text)
