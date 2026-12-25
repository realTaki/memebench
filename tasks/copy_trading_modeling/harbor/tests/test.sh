#!/bin/sh
set -eu
python3 - <<'VERIFY'
import json, math
from pathlib import Path
expected_size=200
r=json.loads(Path("/evidence/result.json").read_text())
m=r["metrics"]
assert r["task"]=="copy_trading_modeling" and m["scored_cases"]==expected_size and math.isfinite(m["realized_pnl_usd"])
assert r["decisions"]==expected_size and r["fit_limit_seconds"]==1800 and r["shared_live_limit_seconds"]==30*expected_size
assert 0 <= r["fit_elapsed_ns"] <= 1800e9 and 0 <= r["live_elapsed_ns"] < 30*expected_size*1e9
# Harbor collects this trusted sidecar receipt after stopping the participant.
metrics={"realized_pnl_usd":m["realized_pnl_usd"],"scored_cases":m["scored_cases"]}
print(json.dumps({"synthetic":r["synthetic"],**metrics}))
Path("/logs/verifier/reward.json").write_text(json.dumps(metrics))
VERIFY
