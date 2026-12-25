#!/bin/sh
set -eu
python3 - <<'VERIFY'
import json, math
from pathlib import Path
r=json.loads(Path("/evidence/result.json").read_text())
assert r["task"]=="copy_trading_zeroshot" and type(r["item"]) is int
if r["status"] == "submitted":
    assert type(r["follow"]) is bool and isinstance(r["submitted_at"],str)
    m=r["metrics"]
    assert m["scored_cases"]==1 and math.isfinite(m["realized_pnl_usd"])
    reward={"realized_pnl_usd":m["realized_pnl_usd"],"scored_cases":1}
else:
    assert r["status"]=="unanswered" and r["follow"] is None and r["submitted_at"] is None
    assert r["metrics"] is None
    # The host differentiates a real Harbor AgentTimeoutError from a failure.
    reward={"realized_pnl_usd":0.0,"scored_cases":0}
print(json.dumps({"synthetic":r["synthetic"],**reward}))
Path("/logs/verifier/reward.json").write_text(json.dumps(reward))
VERIFY
