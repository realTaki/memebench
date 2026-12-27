# Q1: Which MCP information changes copy-trading decisions?

The target native **ZeroShot** experiment uses **Simple + GPT-6 Luna (Medium)** on the same 200 paper cases (seed
42). The five intended arms use identical prompts, 18 evidence tool schemas, subscription
OAuth and a 300-second Harbor Agent phase. The mask must act inside the
evaluator after the normal evidence policy and before materializing **any**
JSONL page or chart in the participant's read-only query directory.
The historical delegated adapter supplied identity text to the coin analyst
and forwarded scalar citations; its architecture differs from native local
analysis. Do not pool those results with native attempts.

| Arm | Information withheld |
| --- | --- |
| `full` | No additional mask beyond the standard point-in-time and text policy. |
| `no-name-symbol` | Only the issued name and symbol. Other metadata, including any eligible description, social links and structural flags, remains unchanged. |
| `no-comments` | Reply records (including any reply text supplied by the canonical control), pagination and comment-bot statistics. This measures all supplied comment evidence; the native control uses the standard reply policy. A reply timestamp by itself does not establish that a mutable body had that content at the time. |
| `no-derived-finance` | Precomputed market, entry-relative and wallet performance/position summaries, OHLCV and charts. Preserve lifecycle facts, addresses, entry facts, raw history and the original timing gate. |
| `no-basic-metadata` | Direct launch/graduation facts, creator/pool identifiers, structural flags and direct launch anchors in early-buy, bundle and overview chart metadata. Keep name and symbol, chart pixels and caller-specified fixed windows. |

Whole-page masks report unavailable evidence, not a measured zero. Identity
fields use nulls; row counts and pagination are unchanged
even for identity-only rows. The intervention is on **supplied evidence**:
addresses, trade history, chart shape and independent detector outputs
can still provide indirect clues. Tool use is the agent's choice.

## Native Harbor readiness and reproduction

All five native profiles now use the evaluator-side
[evidence projection](../../tasks/copy_trading_zeroshot/mcp/evidence_projection.py)
and the common direct-native P&L v5 protocol and
`paper-aligned-copy-pnl-v5-zeroshot-initial-metadata` instruction (frozen SHA-256 `0e1c13073630b40771a4c1a2c69f49a6a7363e99f1a26b85c1f1a75b3e01969b`). Previous prompt versions are separate historical conditions, not controls for this rerun. The treatment is configured by the
trusted runner and recorded in the native job plan; it cannot be selected by
the Agent. The evaluator applies it before local query artifacts are
materialized, including initial name/symbol and launch metadata. In the no-name-symbol arm the initial pair is withheld; in no-basic-metadata launch URI is withheld with the existing lifecycle fields. All arms bind the same initial-signal metadata proof. The [offline projection regression](../../tasks/tests/test_q1_evidence_projection.py)
checks the native mapping without model calls.

```sh
cd experiments/Q1-mcp-ablation
for arm in full no-name-symbol no-comments no-derived-finance no-basic-metadata; do
  "./$arm/run.sh" --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
done
```

Remove `--dry-run` for actual evaluation. All entries call the same
[canonical Harbor runner](../../tasks/_harbor/README.md)
as the native benchmark (seed 42, 200 paper-cohort cases, independent Agent
containers, 300 seconds, 1 CPU/6 GiB Agent and 2 CPU/8 GiB MCP).
Reuse the exact contemporaneous native Simple + Luna full control across
Q1, Q2 and Q3 when its prompt, source, inputs and execution condition match;
otherwise rerun it. The prior reviewed native 200-case Simple baseline
([report](../../benchmarks/copy_trading_zeroshot/native-local-luna-medium-seed42-200.md),
77/200 follow) used a different protocol. It is historical, not a matched
current direct-P&L control. The current native full and no-name-symbol ZeroShot arms now have
verified scores; keep original archived results unmodified.

The historical `policy.py`, `audit.py` and scorer are not current native
execution interfaces; use the pinned historical checkout to reproduce them.
For the current arms, retain job/source and projection hash, exact ordered
roster, complete ledger, usage and submitted/failed/timeout status. Keep
private per-case logs outside published results.

### Current native ZeroShot N200 (2/5 verified)

| Arm | Verified cases | Follow rate | P&L | ROI | Report |
| --- | ---: | ---: | ---: | ---: | --- |
| Full | 200 | 40.5% | −$4.96 | −2.88% | [Current full control](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-luna-simple-seed42-200.md) |
| No name/symbol | 200 | 44.5% | +$4.38 | +2.24% | [Arm report](no-name-symbol/native-zeroshot-v5-result-n200.md) |
| No comments | Pending | | | | |
| No derived finance | Pending | | | | |
| No basic metadata | Pending | | | | |

The exact paired 200-case V1 replay gives 38 changed decisions (23 skip→follow,
15 follow→skip), +$9.33 P&L, descriptive mint-cluster 95% case-mix interval
−$17.03 to +$42.86. Identical successful market/history coverage (200/200 each).
The masked arm retained 65 original accepted answers and resumed its remaining
135 after a reviewed host-only transport repair; the invalidated infrastructure
attempt is disclosed separately. One run per condition with distinct source and
peer exposure; no causal or pooled five-arm claim. [Verified aggregate](no-name-symbol/native-zeroshot-v5-result-n200.json).

## Current Modeling v6 / N500: the same scientific question in a persistent session

Select `--task copy_trading_modeling` with any existing arm `run.sh`. This
mode uses Simple + Luna, seed 42, its own 500 chronological paper signals,
1,800 s fit and a shared 15,000 s live budget, one persistent native Agent and
progressive as-of/keyset history. The common v6 template is unchanged;
the rendered N500 prompt and ordered cohort are pinned in the
[task-separated experiment design](../README.md).
The new [Modeling evaluator projection](../../tasks/copy_trading_modeling/evidence_projection.py)
is applied before participant-visible results or files in **both** phases:

| Arm | Modeling treatment on the eight existing tools |
| --- | --- |
| `full` | Original native v6 history, initial signal and market output unchanged. |
| `no-name-symbol` | Name/symbol in current signal, `tokens` name/symbol, `launches` launch_name/launch_symbol become null; keep rows, other fields and raw history. |
| `no-comments` | `history_query` for `replies` returns the same fixed withheld receipt, no file or count. The original Modeling history already has no retrospective comment-bot totals. |
| `no-derived-finance` | Remove precomputed market financial statistics and withhold token_ohlcv; the Agent may calculate financial statistics from retained raw trading history. Modeling never offered the extra ZeroShot derived wallet tools. |
| `no-basic-metadata` | Withhold direct lifecycle/creator/pool/structural fields in signal, market and history pages while keeping launch name/symbol. Launch catalog pagination must not reveal direct launch time via receipt/cursor; launch creator/time-filter probes and snapshot update-authority filter are withheld. Token lookup, cursor continuation and raw transaction history remain available. |

The interventions are **task-specific availability contrasts**, not identical
feature-count changes across tasks; no-name-symbol may still have indirect
identity cues, and no-basic-metadata preserves row existence and chronological
ordering rather than forbidding inference. Modeling retains raw trading and
transfers unchanged across all arms. Every N500 plan and evaluator receipt,
including the full arm, must bind the explicit projection and source hash.
Reuse the matching completed N500 Simple + Luna mainline full-evidence job
as the common full arm for Q1/Q2/Q3 rather than duplicating inference.
No-model qualification does not constitute a score.

```sh
for arm in full no-name-symbol no-comments no-derived-finance no-basic-metadata; do
  "./$arm/run.sh" --task copy_trading_modeling --shared /path/to/shared-v1 --examples /path/to/examples-v2 --dry-run
done
python ../native_score.py --task copy_trading_modeling --question Q1 \
  --shared /path/to/shared-v1 --examples /path/to/examples-v2 \
  --job full=/private/full --job no-name-symbol=/private/no-name-symbol \
  --job no-comments=/private/no-comments --job no-derived-finance=/private/no-derived-finance \
  --job no-basic-metadata=/private/no-basic-metadata
```

Only complete, verified runs enter the paired analysis. A withheld category
is not a zero observation or a failed question, and a late/incomplete Modeling
run is not a full 500-decision score. A completed N200 arm cannot supply any
part of its replacement; the new current five-arm contrast requires all
five complete matching N500 arms.

### Current native Modeling N500 (3/5 verified)

| Arm | Verified cases | Follow rate | P&L | ROI | Report |
| --- | ---: | ---: | ---: | ---: | --- |
| Full | 500 | 0.2% | +$0.60 | 15.12% | [Current full control](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md) |
| No name/symbol | 500 | 20.0% | +$21.24 | 6.59% | [Arm report](no-name-symbol/native-modeling-v6-result-n500.md) |
| No comments | 500 | 47.0% | +$20.47 | 4.03% | [Arm report](no-comments/native-modeling-v6-result-n500.md) |
| No derived finance | Pending | | | | |
| No basic metadata | Pending | | | | |

Exact matched 500-case replay: 101 changed decisions (100 skip→follow, one follow→skip), +$20.63 paired P&L (case-mix interval −$15.91 to +$60.64). One run per condition with different source/peer exposure; two other masks remain pending, and no causal or pooled five-arm claim is made. [Verified aggregate](no-name-symbol/native-modeling-v6-result-n500.json).

Exact paired no-comments V2 replay: 236 changed decisions (235 skip→follow,
one follow→skip), +$19.86 P&L (case-mix interval −$25.80 to +$77.35). Neither
the full nor masked session requested or received comment-specific evidence
in fit or live. Successful market/history use was 3/500 vs 500/500; direct
removal of consumed comments cannot explain the observed difference.
[Verified aggregate](no-comments/native-modeling-v6-result-n500.json).

### Historical native Modeling N200 observations (not current N500)

| Arm | Verified cases | Follow rate | P&L | ROI | Report |
| --- | ---: | ---: | ---: | ---: | --- |
| Full | 200 | 0% | $0.00 | N/A | [Original full control](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-simple-seed42-200.md) |
| No name/symbol | 200 | 64.5% | +$47.45 | 28.32% | [Arm report](no-name-symbol/native-modeling-v6-result.md) |
| No comments | Not run (N200) | | | | |
| No derived finance | Not run (N200) | | | | |
| No basic metadata | Not run (N200) | | | | |

The historical completed no-name-symbol arm reused the original verified full control, with no duplicate model inference. Its same-roster paired P&L contrast is +$47.45 (case-mix 95% mint-cluster interval +$8.45 to +$99.55); excluding two largest absolute flips leaves +$16.65 as descriptive sensitivity. All 200 initial names/symbols were explicitly null and intended legal signal fields remained present. Distinct executable revisions, recovery/logger and actual peer exposure, and one run per arm prevent causal attribution to the mask alone. The [aggregate](no-name-symbol/native-modeling-v6-result.json) records exact jobs and condition evidence. It is a restricted historical Q1 result rather than a full-evidence mainline leaderboard point. These N200 observations stay archived, not reused as current controls or reported as progress toward the N500 five-arm comparison. ZeroShot is a separate task.

## Historical V9 results (not Harbor)

[results.json](results.json) remains the reviewed old 1,000-decision result
from the pinned V9 execution. Full followed 18/200 (9%); the largest old
follow-rate contrast was derived-finance removal (−8 percentage points).
Native full follows 77/200 (38.5%, +29.5 pp relative to the old full).
The baseline shift exceeds every historical masking contrast; those effects
cannot be treated as results of the native architecture. V9's 198/200
displayable name/symbol pairs and the repaired release's 200/200 availability
are also distinct input conditions.

## Analysis

The current benchmark objective is realized USD P&L. Compare it and ROI
(undefined at zero investment), gross USD investment, follow-rate difference
in percentage points, and paired flips versus full across **all matched
decisions (ZeroShot 200; Modeling 500)**. The historical follow-rate analysis remains a useful diagnostic. Scale the first copied buy to $1 and mirror subsequent
adds and reductions. A secondary identity comparison uses only the pairs
available before inference, irrespective of observed tool calls.

The paired percentile intervals resample mints with replacement 10,000
times (seed 42), keeping both arms together. Normalize dollar totals back
to the matched task's case count, recompute each ROI as total P&L / total invested, and report
valid denominators and leave-one-mint influence. These are descriptive,
unadjusted case-mix intervals, not model-repeat uncertainty or tests of
four independent effects. Keep raw ledgers, trace files and drafts private;
only reviewed aggregate results belong in `results.json`.
