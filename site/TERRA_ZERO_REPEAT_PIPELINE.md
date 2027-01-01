# Terra ZeroShot descriptive repeats

This pipeline is for the three existing Terra Medium ZeroShot configurations
(200 fixed paper-sample cases, seed 42, full evidence). Each configuration's
verified historical main-board Core is observation 1; only two new complete
native runs are needed for total (n=3). It does not change or replace the
separate prospective Terra Modeling500 solo performance study.

## Eligibility and publication

On the authoritative Toronto checkout, after the native run naturally terminates,
use the retained native job and model-free qualification / actual launch receipts:

```bash
processing/runtime/benchmark-python/bin/python site/register_terra_z_repeat.py \
  --job <actual-native-job-id> \
  --qualification <actual-approved-qualifier-directory> \
  --harness Pi \
  --ordinal 2
```

Use `Pi`, `Codex`, or `Simple`; ordinal 2 or 3 only. The command requires
a clean canonical checkout, a genuine completed END0, the exact 200 scored
ledger, matched historical source roster/configuration, verified resource
and network receipts, and actual qualification/admission evidence. It does
not launch inference, access credentials, or push a commit. It independently
checks the native scorer, original Parquet-derived score, and paired
historical choices; preserves genuine timeouts/provider-blocked no-answer
outcomes as nonparticipation with separate counts; seals private hashes;
then adds the aggregate-only report to the accepted registry and refreshes
both Mainboard and Progress from the same full-case observations.

A registry entry is added only for a real accepted run. No standalone Core
duplicate is registered. The historical Core is included automatically once
when a configuration first gains an accepted repeat. Missing/unmetered cache
fields remain unknown; only defined axis pairs enter the representative point.
All full P&L/follow observations enter the equal-run means; undefined ROI is
not replaced by zero. Confirmed provider block and timeout remain separate,
not reasons to re-run a complete cohort. Actual peer/resource overlap is
recorded and not called an original formal solo timing result.

Run these checks before the scoped commit and push:

```bash
python3 -m unittest discover -s site -p 'test_*.py'
python3 site/repeat_metrics.py
node --check site/assets/leaderboard.js
git diff --check
```

Inspect the exact actual native coordinator and its owned resources separately
before admitting a replacement into the vacant slot. Confirm the pushed SHA,
Pages deployment and browser readback. The fixtures in
`test_terra_z_repeats.py` exist only inside temporary directories and never
register or publish fictitious outcomes. Historical 39 observations and their
hidden reproducibility receipts remain unchanged; new Terra ZeroShot
observations have no trim data, and the chart has no trimming control.
