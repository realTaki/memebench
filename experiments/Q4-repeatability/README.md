# Q4: Within-configuration repeatability

What changes when the **same** model, Harness, task and data are run again?
This experiment measures repeatability and economic variation, not a ranking
between models or Harnesses.

## Frozen design

[manifest.json](manifest.json) records the owner-approved design: Luna Medium
with Simple, Pi and Codex SDK, separately on ZeroShot and Modeling. Each of the
six model/Harness/task combinations has **three** genuinely independent runs of
the same seed-42, 200-example paper cohort (the two pinned private V1 datasets).
Use the canonical direct-native P&L v4 protocol and prompt version
`paper-aligned-copy-pnl-v3` with the owner-approved natural scoring-rule clarification.
The manifest pins the exact ZeroShot instruction and the Modeling template
and rendered seed-42/N200 instruction hashes. A first exact completed v3 official run may be reused
as repetition 1; if all six qualify, only 12 extra runs (2,400 decisions) are
needed. Otherwise run the unmatched first repetition as well. No repetitions
have started here. Launch only after the current core and Q1–Q3 finish and the
exact execution inputs are frozen. Prioritize Modeling + Simple + Luna first:
the observed **v2** all-skip Modeling run motivates repeatability analysis, not
a target to tune away. Preserve the v2 result separately: it is not an eligible
R1 under the final v3 condition. Only a completed, matching v3 core run can
serve as R1. Never force a follow decision or change the prompt based on its score.

For a combination, freeze the profile bytes, task instruction digest, relevant
execution source and MCP source, ordered roster identity, resource/network
condition and execution topology *before* the new repetitions. The source
comparison includes runtime source, the participant archive allowlist and
package locks and the final visible-session logging implementation; a docs-only
Q4 commit does not by itself change the runtime.
The pre-fix Modeling Simple image exposed four prior aggregate-result JSON
files (actual reads unknown; original result retained). Freeze the clean
participant archive from commit `59ce4d0` or a later qualified source before
new repetitions. Commit `51acfe3` is the earliest source that includes both
the final v3 instruction and the native session logger, not a claimed live
receipt. Freeze each combination's actual qualified execution and MCP source
from its launch receipts, with the same artifact contract for all repeats:
ZeroShot writes one visible session log per case
(`private/agent-telemetry/case-*/session.jsonl`); Modeling writes one
fit/live session log (`private/session.jsonl`). The native job retention
receipt records the selected pattern. A timeout can have a partial log;
that does not change its task score.
A core run with a different prompt, model, code, evidence projection, roster,
logging/participant archive condition or execution condition is not R1.
Modeling must use the same seeded cutoff/ordered live signals each time and
perform a new fit. ZeroShot keeps its normal fresh case containers. Replace
the Agent context, local workspace, query state and MCP session between
repetitions; do not feed a prior answer, fit, conversation or local cache into
another repetition. Native provider-side cache use is observed/reported, not
manually altered. Record any peers running during each repetition so resource
contention is visible; use the same intended execution condition across repeats.

## Execution and receipt

Reuse the existing `benchmarks/<task>/<model+Harness>/` profile and its canonical
`tasks/_harbor/run.py` entry unchanged. Do not construct a Q4 runner or add
artificial strategy/tool limits. Use the canonical `--seed 42 --size 200
--paper-sample` and pinned dataset mounts. A no-model `--dry-run` before start
provides the real task descriptors, prompt digest and roster commitment. Run
each approved repetition with a separate native job directory. Record its
actual job ID, fresh-context/workspace/MCP evidence, peer overlap, and whether
R1 is a previously completed exact core run. A timeout or no-answer remains a
measured status; unresolved infrastructure failures/incomplete Modeling are
not a completed repetition. Review failures separately, preserving original
receipts rather than silently choosing a favorable rerun.

Save the freeze and condition record under private `processing/` before
publication. The record contains `configuration` (manifest path),
`profile_sha256` (Git blob bytes), `source_sha256` and
`mcp_source_sha256` (analysis module's `source_signature(commit, configuration)`),
`task_instruction_sha256`, `ordered_identity_sha256` (ZeroShot
`queue_sha256`; Modeling its named ordered digest), `execution_topology`
(default `single-agent-job` if absent), `network_policy`, and three
`repetitions` entries. Each entry has `repetition` (1/2/3), `job` (native
job directory name), `fresh_context`, `fresh_mcp_and_workspace`,
`peer_overlap` (list of overlapping job identifiers, empty if none), and
`reused_core_run` (true only for an exact R1). These are actual launch/finish
receipts, not inferred claims. Do not include credentials or raw conversation
or data in this record.

## Analysis

Use existing native batch results, private decision ledgers and matching
trusted roster. The analysis validates their identity and calls the same
`score_run.replay_metrics` scorer for every repetition and an all-follow
counterfactual over the exact cohort. It does not call a model.

```sh
# Use existing Harbor Python environment with pyarrow.
python experiments/Q4-repeatability/analysis.py --task copy_trading_zeroshot \
  --harness simple-agent --shared /path/to/shared-v1 \
  --examples /path/to/examples-v1 --condition-record /private/frozen-q4.json \
  --jobs /private/R1 /private/R2 /private/R3 --output /private/q4-aggregate.json \
  --case-output /private/q4-case-agreement.json
```

Report, per combination:

- Three-way exact agreement across the same questions; pairwise agreement
  and directional follow→skip / skip→follow flips for R1/R2/R3.
- Both the complete **scored-action** cohort (timeout/no-answer scores no
  trade) and **answered-only** comparison with actual denominators. A missing
  answer is not proof the model intentionally chose skip.
- Each run's follow rate, capital, realized USD P&L, ROI, and status counts.
  Show min, max and population standard deviation across the three repeats.
  ROI is undefined for no investment; report null and the number of valid
  repetitions rather than treating undefined ROI as zero.
- All-follow baseline from the identical roster, and each repetition's P&L
  difference and ROI difference where defined. Keep economic outliers in the
  official result; investigate actual defects and research implications
  separately. Do not replace official outcomes with trimmed scores.
- Keep per-question action/status agreement and raw ledger private. Commit
  reviewed aggregates only, never case IDs, credentials or raw traces. The
  three-repeat variability is descriptive, not a population confidence
  interval or an ordering of models.

The initial scope is only these six Luna combinations. Other model profiles
require explicit later scope and the same qualification/freeze.
