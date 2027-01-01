# Q4: Within-configuration repeatability

[Chronological disagreement audit](chronological-persistence.md) compares the seven existing exact triplets without new inference. The [registered Terra Pi/Codex solo follow-up](terra-pi-codex-modeling-solo-plan.md) is a separate prospective cohort.
The [completed Terra ZeroShot descriptive triplets](terra-zeroshot-descriptive-stability.md) retain each historical Core once and two further accepted runs per Harness; these are not the Modeling solo study.

What changes when the **same** model, Harness, task and data are run again?
This experiment measures repeatability and economic variation, not a ranking
between models or Harnesses.

## Frozen design

[manifest.json](manifest.json) records the owner-approved design: Luna Medium
with Simple, Pi and Codex SDK, separately on ZeroShot and Modeling. Each of the
six model/Harness/task combinations has **three** genuinely independent runs
on its own fixed seed-42 paper cohort. Both use the pinned shared [V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1) data.
ZeroShot retains **200 questions per repetition** on the original [task V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1). Modeling uses **500**
questions per repetition, a 30-minute fresh fit and 250 minutes of shared live
time (15,000 seconds) on the verified numbered [task V2](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/2). Never mix the two task cohorts.
Both tasks use the verified launch-time metadata policy. ZeroShot retains its
existing v5 proof-pack pin. Modeling V2 stores initial metadata in the versioned
Parquet itself, with the [verified full-file SHA-256](../../docs/kaggle-task-metadata-v2/verification.json)
`4f367588460616b7f276da68ecbbdaa1fe8e46c8b282a2bd050093b1d97d7699`.
No roster-specific proof sidecar is required for V2. ZeroShot uses
`local-query-artifact-native-direct-pnl-v5` and
`paper-aligned-copy-pnl-v5-zeroshot-initial-metadata`; Modeling uses
`local-query-artifact-native-direct-pnl-v6-modeling-dynamic-t` and
`paper-aligned-copy-pnl-v6-modeling-dynamic-t`. Directly available initial
metadata follows the common verified earlier launch policy; small derived
summaries are returned through MCP, while detailed history remains in local
files. Modeling advances history to each issued signal's time/block after its
seeded fit cutoff and uses chronological as-of keyset pagination
(`asof-time-ordered-keyset-v1`) for history pages. The manifest pins both prompts/templates (including
rendered seed-42/N500 Modeling), release identity and the corresponding exact
metadata proof (original V1 pack or actual V2 Parquet digest).

Budget **18 independent groups**: nine ZeroShot groups (1,800 questions)
and nine Modeling groups (4,500 questions). The existing 200-question Modeling
groups cannot be R1 for the 500-question condition. If a later official group
has the exact new condition and meets every source, fresh-run and load gate,
it may be explicitly reviewed as repetition 1; otherwise all 18 groups remain
new. Earlier groups and ablation arms cannot be relabeled as Q4 repetitions.
The pre-freeze audit at `fff17e4` established no automatic R1 reuse; this
larger Modeling cohort does not alter the ZeroShot eligibility rules.
Q4 launched after current core and Q1–Q3 completed and actual
execution inputs were frozen. The individual Simple Modeling R1/R2, fresh Simple ZeroShot R1, Pi ZeroShot
R1/R2/R3 and Pi Modeling R1/R2/R3 plus the synchronized Codex replacement R1/R2/R3 pairs below are strict-qualified complete. Original Codex Modeling R1/R2 native scores are complete but unqualified after the original ZeroShot R1 stopped; separately archived below. Both Pi canonical
triplet condition gates passed with all actual peer terminal receipts. Prioritize Modeling + Simple +
Luna first; never force follows or change prompts based on scores.

The 500-question Modeling roster uses the same UTC cutoff
`2024-10-17T14:43:57.963Z`; at the pinned release it includes all 200 original
questions. Its independently calculated all-follow reference (canonical
source `fc3f69d`, seed 42) is **$1,054.7162 invested, +$67.3329 net P&L,
6.38398% ROI**, with 227 winning, 265 losing and 8 flat trades.
The analyzer recomputes this reference with the existing scorer and checks
the fixed roster identity, rather than scaling the 200-question result.

For a combination, freeze the profile bytes, task instruction digest, relevant
execution source and MCP source, ordered roster identity, resource/network
condition and execution topology *before* the new repetitions. The source
comparison includes runtime source, the participant archive allowlist and
package locks and the final visible-session logging implementation; a docs-only
Q4 commit does not by itself change the runtime.
Use the clean participant archive and native session logger in each task's
qualified source recorded in the manifest. ZeroShot v5 retains `ffda4eb`
(runtime and proof pack from `5821bf7`) from the paired native no-model
qualification. The earlier Modeling pagination source `01036a3` qualified
the v6 protocol, not the new 500-question execution condition. The numbered
V2 data release is now independently verified, including every original
row and initial metadata field's as-of legality. The actual dual-lane native
no-model qualification at `eb9d40ba230a145dbc68583b16a49c53f34d23f5`
verified Modeling's 500-question V2 and ZeroShot's original 200-question V1
server-owned roster/prompt/time conditions. The manifest records both exact
qualification plan, admission and roster digests and sets the minimum
Modeling execution and effective MCP sources to that qualified commit.
ZeroShot's original V1 dataset, cohort, proof and minimum source stay intact;
new source at or after the server-roster transition requires its actual
server admission. The minimum source is not a completed model run or Q4
repetition: freeze each combination's
actual qualified execution and MCP source from its launch receipts, and use
the same artifact contract for all repeats. Freeze the actual signal identity
policy and metadata digest, matching the native job plan, receipt, and
published aggregate where applicable. ZeroShot V1 uses the original committed
pack bytes. Modeling V2 requires the exact official Parquet and full digest
checked by the canonical release verifier, not a Git JSON file. The independent
MCP server roster admission also binds the actual cohort, source, input release
and roster SHA; its individual digest may vary per run with the source stamp
while the stable ordered identity and treatment must remain exact. No raw proof
records need to appear in the Q4 report.
ZeroShot writes one visible session log per case
(`private/agent-telemetry/case-*/session.jsonl`); Modeling writes one
fit/live session log (`private/session.jsonl`). The native job retention
receipt records the selected pattern. A timeout can have a partial log;
that does not change its task score.
A core run with a different prompt, model, code, evidence projection, roster,
identity policy/metadata proof, logging/participant archive condition or execution
condition is not R1.
Modeling must use the same seeded fit cutoff/ordered live signals each time,
perform a new fit, and advance history to each issued signal boundary. The
analysis checks the actual per-ordinal accepted-time history receipts.
ZeroShot keeps its normal fresh case containers. Replace
the Agent context, local workspace, query state and MCP session between
repetitions; do not feed a prior answer, fit, conversation or local cache into
another repetition. Native provider-side cache use is observed/reported, not
manually altered. Use the tracked shared coordinator to establish the actual peer/resource
condition (also for an idle second lane). Before launch declare a solo or paired
peer configuration, not a specific peer job ID or a time threshold. Record the
actual overlap intervals; durations can naturally differ across repeats.
The evidence covers other native jobs in the same shared coordinator, not
unmeasured operating-system activity or unrelated services.

## Current individual repetitions

| Task | Harness | R1 | R2 | R3 |
| --- | --- | --- | --- | --- |
| ZeroShot 200 | Simple | [74/200 follows, +$12.17](zeroshot-simple-r1.md) | [Prospective R2](simple-provider-block-v1-results.md) | [Prospective R3](simple-provider-block-v1-results.md) |
| ZeroShot 200 | Pi | [107/200 follows, +$0.45](zeroshot-pi-r1.md) | [105/200 follows, +$3.82](zeroshot-pi-r2.md) | [105/200 follows, +$11.14](zeroshot-pi-r3.md) |
| ZeroShot 200 | Codex | [86/200 follows, +$19.57](zeroshot-codex-r1-replacement.md) | [89/200 follows, +$20.80](zeroshot-codex-r2-replacement.md) | [82/200 follows, +$10.44](zeroshot-codex-r3-replacement.md) |
| Modeling 500 | Simple | [156/500 follows, +$49.27](modeling-simple-r1.md) | [0/500 follows, $0 (ROI N/A)](modeling-simple-r2.md) | [Prospective R3](simple-provider-block-v1-results.md) |
| Modeling 500 | Pi | [216/500 follows, +$17.28](modeling-pi-r1.md) | [2/500 follows, −$1.20](modeling-pi-r2.md) | [212/500 follows, +$24.38](modeling-pi-r3.md) |
| Modeling 500 | Codex | [213/500 follows, +$72.98](modeling-codex-r1-replacement.md) | [298/500 follows, +$65.31](modeling-codex-r2-replacement.md) | [252/500 follows, +$82.53](modeling-codex-r3-replacement.md) |

**18 allocated Q4 slots completed: 15 strict original-policy + 3 separately verified prospective-policy.** The [prospective protocol](provider-block-v1-plan.md) and [verified Simple results](simple-provider-block-v1-results.md) remain separate from the original strict manifest and scores. New ZeroShot R2/R3: 83/200 follows, +$5.17, and 77/200, +$27.53; new Modeling R3: 1/500, −$0.97. All 900 answered, zero observed provider blocks. The two new ZeroShot repeats have 74% exact decision agreement and $11.18 two-observation descriptive population P&L SD. There is no pooled old/new Simple triplet, and one new Modeling result does not yield a repeatability estimate. All three native completions satisfy their prospectively frozen same-profile physical peer condition.

The progress page also shows a [post-hoc descriptive joint overview of all three Simple runs](simple-all-runs-descriptive.json) on each task. The original six native ledger hashes, ordered sample identity, scored denominators and follow counts were directly verified by [the aggregate reader](simple_all_runs_descriptive.py). Provider-block handling was not exercised in any accepted Simple run, and the original ZeroShot R1 timeout counts as no trade under the fixed scorer. The combined view reports economic follow/no-trade outcomes, not a new strict-qualified same-policy triplet. Existing same-policy results and acceptance gates remain unchanged.

Modeling 8/9, ZeroShot 7/9: **original-policy** strict-qualified complete repetitions. Two other original Codex Modeling attempts have complete independently verified native scores but are not counted. Both Pi triplets verified. Both Simple
Modeling repeats and the fresh ZeroShot R1 independently pass their exact
official V2/V1 replay and frozen identity gates. Modeling R1: 17.56% ROI
on $280.50, +$49.27 P&L; R2: all 500 genuine skips, $0 capital/$0 P&L
and undefined ROI. Simple ZeroShot R1: 9.00% ROI on $135.18, +$12.17 P&L.
Pi ZeroShot R1: 0.19% ROI on $237.48, +$0.45 P&L; R2: 1.84% ROI
on $208.31, +$3.82 P&L; R3: 5.10% ROI on $218.58, +$11.14 P&L.
All three 200 answered.
Pi Modeling R1: 3.26% ROI on $530.05, +$17.28 P&L; R2: −39.95% ROI
on $3.00, −$1.20 P&L; R3: 5.08% ROI on $479.69, +$24.38 P&L. All three 500 accepted.
The original Simple ZeroShot #153 failed attempt
is excluded; fresh R1 started from question 1. The verified environmental
load from that stopped peer is separate from the new scored repetition.
Fresh ZeroShot R1 and Modeling R2 have sealed 315.854097 s of overlap;
Modeling R2 also observed 1,560.127066 s of overlap with the later-stopped
Simple ZeroShot R2. The stopped peer and its unsubmitted final error are
environmental evidence only, not a scored repetition. Pi ZeroShot R1 has
6,077.268489 s of now-confirmed overlap with completed Pi Modeling R1.
Actual sealed Pi ZeroShot R2 overlaps Modeling R1 1,085.433599 s and
Modeling R2 1,920.976260 s, superseding earlier observed bounds; it
also overlapped ongoing Modeling R3 for 261.288320 s through its terminal.
Pi ZeroShot R3 observed 6,043.604204 s under the same Modeling peer,
which later naturally finished at 18:52:30.211290 UTC. Both canonical triplets
now independently pass actual overlap and all frozen-condition/score gates;
no core run or ablation is reused.

[Original Codex Modeling R1](modeling-codex-r1.md) and [original R2](modeling-codex-r2-unqualified.md) independently passed complete native 500-case score and source checks: 212 follows, +$64.39 (13.18% ROI), and 189 follows, +$39.41 (10.40% ROI), respectively. [Original Codex ZeroShot R1](zeroshot-codex-r1-stopped.md) stopped with 158 accepted cases; unchanged strict final peer gate failed on absent cancelled-successor artifact proof. Both original complete Modeling attempts are **unqualified**, not counted in formal repeatability. Observations remain visible as archive; fresh synchronized replacement pairs must qualify under the identical frozen protocol. No gate change or partial score admission.

The **fresh synchronized Codex replacement R1 pair** passed both natural native terminal receipts, full official score replays and strict same-profile common-MCP peer policy. ZeroShot 86/200 follows, +$19.57 P&L; Modeling 213/500 follows, +$72.98 P&L. Actual overlap 3965.280321 s. The earlier complete unqualified scores remain archived separately. All three fresh replacement pairs now strict-qualified.

The **synchronized Codex replacement R2 pair** independently passed all native terminal, full official replay and strict matched-physical-MCP gates. ZeroShot 89/200 follows, +$20.80 P&L; Modeling 298/500 follows, +$65.31 P&L. Actual overlap 4483.041601 s. The original first R2 replacement attempt lost its host coordinator; its Modeling ledger reached 500 and an independent diagnostic V2 replay found 195 follows and +$73.79, but native Harbor terminal proof is absent and it receives no strict score. Its ZeroShot stopped after one sealed result and the second native decision lacked original verifier/archived receipt. Original incident and all raw artifacts remain immutable and are excluded from the formal repeats.

Interim exact R1/R2 agreement: ZeroShot 73.50% (follow overlap 61/114, κ 0.4617); Modeling 65.00% (follow overlap 168/343, κ 0.3193). See the [complete strict Codex triplets](codex-repeatability.md).

The **synchronized Codex replacement R3 pair** passed all native terminal, official score and strict opposite-mode peer gates, actual overlap 6378.799116 s. ZeroShot 82/200 follows, +$10.44 P&L; Modeling 252/500, +$82.53 P&L. Both [canonical Codex triplets](codex-repeatability.md) now pass with all three actual independent pairs and unchanged frozen conditions.

Pi Modeling R1 has one explicitly reviewed prelaunch derived metadata
correction, not an execution or score change: the original immutable record
retains one copied Simple profile source signature; actual no-model qualifier,
source, physical image, prompt and roster were already correct. A separate
true-time post-run correction and independent audit establish all 24 frozen
fields. See the [individual report](modeling-pi-r1.md) for exact chronology,
original and corrected hashes. No prelaunch receipt was rewritten.

Interim two-repeat Simple Modeling comparison (500 matched cases only):
R1 follow 31.2% versus R2 0%; 156 R1-only follows, 344 shared skips and
zero both-follow. Raw agreement 68.8% arises entirely from shared skips;
follow intersection/union 0/156 = 0%, Cohen's kappa = 0. These are pair
descriptors, not final three-repeat statistics. The existing native logs
record R1 two successful fit history pages (2,000 rows), R2 one failed
history-table invocation and one successful page (10 rows); R1 live
structured market/history read coverage 500/500, R2 3/500. R2's first
decision was already skip; neither this contrast nor different actual
peer durations establishes causation.

Interim two-repeat Pi Modeling comparison: R1 follow43.2%, R2 0.4%;
283 shared skips, 215 R1-only follows, one R2-only follow, one common
follow. Raw agreement 56.8%; follow intersection/union 1/217 = 0.46%,
Cohen's kappa 0.0012577. Actual live successful structured market/history
ordinal coverage 500/500 versus 16/500; R2's 491 consecutive genuine
skips began long before its one late compaction. No causal effect.

Interim two-repeat Pi ZeroShot comparison: R1 follow 53.5%, R2 52.5%;
86 shared follows, 74 shared skips, 21 R1-only and 19 R2-only follows.
Raw agreement 80%; follow intersection/union 86/126 = 68.25%, Cohen's
kappa 0.598595. R1→R3 agreement 86%, follow overlap 92/120, kappa
0.719017; R2→R3 agreement 85%, overlap 90/120, kappa 0.699248. No causal inference from peer durations.

[Completed Pi triplet results](pi-repeatability.md): ZeroShot all-three
agreement 151/200 (75.5%), pair 80/86/85%; Modeling 229/500 (45.8%),
pair 56.8/77.2/57.6%. All 229 Modeling unanimous decisions are skips.
Exact canonical [ZeroShot JSON](pi-zero-triplet.json) and [Modeling JSON](pi-modeling-triplet.json).

## Separate Terra solo extension

[Terra Medium × Simple Modeling500 solo repeatability](terra-simple-modeling-solo-results.md) is a separately preregistered three-repeat cohort with the prospective persistent STOP policy. All three independently verified 500/500: 349 / 366 / 355 follows, +$83.34 / +$80.29 / +$79.99 net (10.55% / 9.89% / 10.07% ROI). Across all three, 466/500 decisions agree (93.2%); mean net +$81.21, population SD $1.51. All three exceed the +$67.33 fixed all-follow reference. The original 15 strict + 3 prospective Luna Q4 slots remain unchanged.

## Execution and receipt

Reuse the existing `benchmarks/<task>/<model+Harness>/` profile and its canonical
`tasks/_harbor/run.py` entry unchanged. Do not construct a Q4 runner or add
artificial strategy/tool limits. Use `--seed 42 --size 200 --paper-sample`
for ZeroShot or `--seed 42 --size 500 --paper-sample` for Modeling, with
shared V1 and the exact respective task examples V1 or V2 mount (the native
entry accepts `--examples-version 1` or `--examples-version 2` to declare
the expected version). An offline `--dry-run` verifies descriptors and
prompt; `--dry-run --qualify-server-roster` verifies actual native MCP-owned
admission when the shared capacity is available. Do not treat an offline
host-generated descriptor as the actual server admission. Run each approved
repetition with a separate native job directory. Record its
actual job ID, fresh-context/workspace/MCP evidence, peer overlap, and whether
R1 is a previously completed exact core run. A timeout or no-answer remains a
measured status; unresolved infrastructure failures/incomplete Modeling are
not a completed repetition. Review failures separately, preserving original
receipts rather than silently choosing a favorable rerun.

Before new repetitions, save the frozen condition under private `processing/`;
read the actual image IDs from the qualified no-model build, then attach each
repetition's native receipts after completion and before publication. The record
contains `configuration` (manifest path), `seed`, task-specific `size`,
`paper_sample`, `profile_sha256` (Git blob bytes), `source_sha256` and
`mcp_source_sha256` (analysis module's `source_signature(commit, configuration)`),
`task_instruction_sha256`, `ordered_identity_sha256` (ZeroShot
`queue_sha256`; Modeling its named ordered digest), `execution_topology`
(`two-agents-shared-mcp` with the actual coordinator receipt), `network_policy`,
`signal_identity_policy` and `signal_metadata_proof_sha256`, the exact `dataset` object and
`roster_origin` (fresh server-owned runs use `mcp-server`),
`evidence_projection` (must be `full`), `evidence_projection_sha256`,
`agent_image_id`, `mcp_image_id` and `resource_condition` (actual
native resource host fields), plus for Modeling
`history_policy`, `history_pagination_policy`, `mcp_image_source_sha256` and `mcp_service_source_sha256`
(null if there is no service overlay). Record effective evaluator source and
actual base image/overlay as distinct provenance; a different overlay or
image condition is not silently treated as the same run. Then record three
`repetitions` entries. Each entry has `repetition` (1/2/3), `job` (native
job directory name), `fresh_context`, `fresh_mcp_and_workspace`, `peer_overlap` (list of actual overlapping native
job stamps, empty if none), and `reused_core_run` (true only for an exact R1).
Add the top-level `peer_load_policy`: either `{"mode":"solo"}` or
a paired policy with `mode: "paired"`, peer `configuration`, `profile_sha256`,
`evaluation_protocol`, and `evidence_projection` (peer treatment).
Each overlap entry includes those four peer identity fields, `job`, `started_at`,
`finished_at`, `overlap_start`, and `overlap_end` (times in UTC ISO format). Source them from
native `result.json`, the peer plan and actual shared MCP resource receipts;
do not invent a peer's finish time if its native job has not closed.
An independently completed repetition may have observed environmental load
from a ZeroShot peer that later stopped with an unscored infrastructure
failure. This is not a completed peer repetition. The analyzer admits only
the actual contiguous native trial/resource prefix, an unsubmitted final
failed trial, matching frozen profile and physical MCP image/container, and
the matching nonzero coordinator stop. Such an overlap is explicitly labeled
`stopped_observed_load`; the native job `finished_at` stays null, while
`last_observed_native_trial_finished_at` and `coordinator_stopped_at` are
separate real stamps. The overlap ends no later than the last observed
finished native trial, not at a guessed job finish. A single immediately
adjacent Harbor trial canceled during environment setup is allowed only if
its native result shows no Agent/verification phase, its original provider,
session and local-tool telemetry files are present and empty, no durable
evaluator receipt exists, and it has no resource-bound Agent or scored
output. Its original cancellation hash and time are retained separately;
the canceled setup never extends the observed load interval. The actual
ordered coordinator lane launch/terminal history must uniquely bind that
job, not a previous or subsequent repetition. Public overlap entries retain
only the failed and canceled trial ordinals, timestamps and hashes, without
the private native trial-name suffixes. The stopped peer's partial decisions
are never a scored Q4 repetition and cannot be spliced into a fresh repetition.

An explicit native provider rejection (including an opaque SSE
`invalid_request_error` inside HTTP 200) is not an ordinary Agent decision,
a genuine per-question time cap, or proof of a local serializer fault.
Preserve the failed attempt and any reported/unknown usage separately.
Under this frozen fresh-repetition protocol, such an incomplete attempt
cannot be resumed into a scored repetition; a fresh independent attempt
must be separately qualified, without replaying the rejected payload.
A future preregistered protocol could distinguish side-effect-free verified
transport failures from model/provider rejection and define case-level
intervention and attempt lineage in advance; that is not a change to this
Q4 condition.
Different peer job IDs and overlap durations are allowed under the same
predeclared configuration. Independent trial/container IDs, actual images,
private evaluator lane paths, individual server-roster admission digests, and Modeling fit/live clock receipts are checked
against the original artifacts instead of relying only on operator booleans.
Do not include credentials or raw conversation or data in this record.

## Analysis

Use existing native batch results, private decision ledgers and matching
trusted roster. Run `python experiments/Q4-repeatability/test_analysis.py` for the offline
condition-admission regressions. The analysis validates their identity and calls the same
`score_run.replay_metrics` scorer for every repetition and an all-follow
counterfactual over the exact cohort. It does not call a model. For Modeling use `--task copy_trading_modeling`
and point `--examples` to the verified V2 directory; the analyzer rejects a
V1 Modeling mount, a V2 ZeroShot mount, and missing or altered server roster
admission on the new execution path.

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
  and directional follow→skip / skip→follow flips for R1/R2/R3. Each pair
  also reports the number both follow, the number either follows, and
  their intersection-over-union ratio (0–1). This isolates agreement on
  selected trades from shared skips; if neither follows any case, the
  ratio is null, not perfect agreement.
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

A historical Modeling result without explicit projection fields can establish
implicit full only if both pinned source trees predate the Modeling projection
module; all current receipts must bind the full projection and exact source
digest. An ablated Q1 run cannot be R1, even if its base profile is identical.

The initial scope is only these six Luna combinations. Other model profiles
require explicit later scope and the same qualification/freeze.
