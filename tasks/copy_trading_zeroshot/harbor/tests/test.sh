#!/bin/sh
set -eu
python3 - <<'VERIFY'
import json, math
from pathlib import Path
r=json.loads(Path("/evidence/result.json").read_text())
m=r["metrics"]
assert r["task"]=="copy_trading_zeroshot" and m["scored_cases"]==1 and math.isfinite(m["realized_pnl_usd"])
assert 0 <= r["seconds"] < 300
# This verifier runs after the participant stops; only sidecar-collected evidence is admitted.
metrics={"realized_pnl_usd":m["realized_pnl_usd"],"scored_cases":m["scored_cases"]}
print(json.dumps({"synthetic":r["synthetic"],**metrics}))
Path("/logs/verifier/reward.json").write_text(json.dumps(metrics))
VERIFY
