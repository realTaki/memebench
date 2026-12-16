"""Private scripted demo, not a ranking. No provider calls or dataset required.

Tested: Python 3.12, kaggle-benchmarks 0.6.3, mcp 1.30.0, pyarrow 26.0.1.
No automatic installation or network downloads.
"""
from base64 import b85decode
import json
import lzma
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import kaggle_benchmarks as kbench


@kbench.task(
    name="MEMEBench Copy Trading Synthetic Demo",
    description="Three invented decisions via scripted MCP agents. Simulated P&L in USD. "
                "No model is evaluated. Not a leaderboard result.",
)
def memebench_copy_trading_synthetic_demo(llm) -> float:
    del llm  # Kaggle supplies a model handle; this task never queries it.
    with TemporaryDirectory(prefix="memebench-demo-") as tmp:
        root = Path(tmp).resolve()
        if SOURCE is None:
            root = Path(__file__).resolve().parents[1]
        else:
            for name, source in json.loads(lzma.decompress(b85decode(SOURCE))).items():
                path = (root / name).resolve()
                if not path.is_relative_to(root):
                    raise ValueError("Invalid source path")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding="utf-8")

        # A fresh Python process keeps the notebook's event loop and credentials
        # out of the three stdio role servers. No dataset mount or provider key.
        output = subprocess.check_output(
            [sys.executable, "-B", "-m", "tasks.copy_trading.synthetic_example", "--replay"],
            cwd=root, text=True,
            env={"HOME": tmp, "TMPDIR": tmp, "PATH": os.defpath, "OPENBLAS_NUM_THREADS": "1"},
        )
    result = json.loads(output)
    roi = "undefined" if result["return_pct"] is None else f"{result['return_pct']:.2f}%"
    print("SYNTHETIC DEMO ONLY · no model evaluated · unranked")
    print(f"Followed {result['followed_cases']}/{result['scored_cases']} invented cases. "
          f"Simulated purchases: USD {result['gross_buy_usd']:.2f}; "
          f"realized P&L: USD {result['realized_pnl_usd']:+.2f}; ROI: {roi}.")
    return float(result["realized_pnl_usd"])


# build_task.py embeds only pinned repository source and its license here.
SOURCE = None
demo_run = memebench_copy_trading_synthetic_demo.run(kbench.llm)
