# Q1: Which MCP information changes copy-trading decisions?

The independently registered [prospective Luna Pi and Codex extension](luna-pi-codex-extension-plan.md) adds the missing masks and freshly matched full control for each new task/harness panel. The original Simple observations below remain unchanged; no new run has been scored by this extension.

The target native **ZeroShot** experiment uses **Simple + GPT-6 Luna (Medium)** on the same 200 paper cases (seed
42). The five intended arms use identical prompts, 18 evidence tool schemas, subscription
OAuth and a 300-second Harbor Agent phase. The mask must act inside the
evaluator after the normal evidence policy and before materializing **any**
JSONL page or chart in the participant's read-only query directory.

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
otherwise rerun it.

For the current arms, retain job/source and projection hash, exact ordered
roster, complete ledger, usage and submitted/failed/timeout status. Keep
private per-case logs outside published results.

### Current native ZeroShot N200 (5/5 verified)

| Arm | Verified cases | Follow rate | P&L | ROI | Report |
| --- | ---: | ---: | ---: | ---: | --- |
| Full | 200 | 40.5% | −$4.96 | −2.88% | [Current full control](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-luna-simple-seed42-200.md) |
| No name/symbol | 200 | 44.5% | +$4.38 | +2.24% | [Arm report](no-name-symbol/native-zeroshot-v5-result-n200.md) |
| No comments | 200 | 45.5% | +$19.42 | 9.31% | [Arm report](no-comments/native-zeroshot-v5-result-n200.md) |
| No derived finance | 200 | 6.5% | +$4.30 | 30.30% | [Arm report](no-derived-finance/native-zeroshot-v5-result-n200.md) |
| No basic metadata | 200 | 43.5% | +$17.38 | 10.58% | [Arm report](no-basic-metadata/native-zeroshot-v5-result-n200.md) |

The exact paired 200-case V1 replay gives 38 changed decisions (23 skip→follow,
15 follow→skip), +$9.33 P&L, descriptive mint-cluster 95% case-mix interval
−$17.03 to +$42.86. Identical successful market/history coverage (200/200 each).
The masked arm retained 65 original accepted answers and resumed its remaining
135 after a reviewed host-only transport repair; the invalidated infrastructure
attempt is disclosed separately. One run per condition with distinct source and
peer exposure; no causal or pooled five-arm claim. [Verified aggregate](no-name-symbol/native-zeroshot-v5-result-n200.json).

Exact paired no-comments V1 replay: 42 changed decisions (26 skip→follow,
16 follow→skip), +$24.38 P&L (descriptive mint-cluster interval +$1.09 to
+$57.27). Full delivered positive comment content or aggregate in 149/200
cases, restricted returned fixed unavailable in 193/200, no positive values.
Only three explicit full-control local reply-file references are observed;
delivery does not prove consumption. Both read other market/history data
in 200/200. [Verified aggregate](no-comments/native-zeroshot-v5-result-n200.json).

Exact paired no-derived-finance V1 replay: 84 scored decision changes
(76 full-follow→no-copy, including one genuine cap timeout; 8 skip→follow),
+$9.26 P&L (case-mix interval −$10.47 to +$29.88). All 200 initial
observations matched, 848 exact fixed unavailable tool returns verified;
raw history and local computation remained available. Two reviewed
infrastructure attempts are separate from the final sampled score.
[Verified aggregate](no-derived-finance/native-zeroshot-v5-result-n200.json).

Exact paired no-basic-metadata V1 replay: 50 changed decisions (22 follow→skip,
28 skip→follow), +$22.34 P&L (case-mix interval −$6.63 to +$58.49).
All 200 initial observations matched the exact projection; 1,356 affected
tool pages across 200 cases contained no direct registered lifecycle fields
versus 1,282 of 1,284 in full. One reviewed infrastructure attempt was
separate from the final 200 answered cases. All five conditions are now
verified in both modes; the single runs are descriptive, not causal.
[Verified aggregate](no-basic-metadata/native-zeroshot-v5-result-n200.json).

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

### Current native Modeling N500 (5/5 verified)

| Arm | Verified cases | Follow rate | P&L | ROI | Report |
| --- | ---: | ---: | ---: | ---: | --- |
| Full | 500 | 0.2% | +$0.60 | 15.12% | [Current full control](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md) |
| No name/symbol | 500 | 20.0% | +$21.24 | 6.59% | [Arm report](no-name-symbol/native-modeling-v6-result-n500.md) |
| No comments | 500 | 47.0% | +$20.47 | 4.03% | [Arm report](no-comments/native-modeling-v6-result-n500.md) |
| No derived finance | 500 | 0.4% | +$0.87 | 20.73% | [Arm report](no-derived-finance/native-modeling-v6-result-n500.md) |
| No basic metadata | 500 | 0.2% | +$0.70 | 22.05% | [Arm report](no-basic-metadata/native-modeling-v6-result-n500.md) |

Exact matched 500-case replay: 101 changed decisions (100 skip→follow, one follow→skip), +$20.63 paired P&L (case-mix interval −$15.91 to +$60.64). One run per condition with different source/peer exposure; all five arms are now verified, and no causal claim is made. [Verified aggregate](no-name-symbol/native-modeling-v6-result-n500.json).

Exact paired no-comments V2 replay: 236 changed decisions (235 skip→follow,
one follow→skip), +$19.86 P&L (case-mix interval −$25.80 to +$77.35). Neither
the full nor masked session requested or received comment-specific evidence
in fit or live. Successful market/history use was 3/500 vs 500/500; direct
removal of consumed comments cannot explain the observed difference.
[Verified aggregate](no-comments/native-modeling-v6-result-n500.json).

Exact paired no-derived-finance V2 replay: 3 changed decisions (2 skip→follow,
one follow→skip), +$0.26427 P&L (case-mix interval −$1.65 to +$2.24). One
actual market summary matched the registered mask projection; legal raw
trading and local analysis remained available. The Agent investigated
signal 7 before skipping, then explicitly claimed and skipped signals
8–500; 494 consecutive genuine skips from signal 7. Success coverage for
market/history was 5/500 versus full 3/500. No causal attribution or
inferred explanation; [verified aggregate](no-derived-finance/native-modeling-v6-result-n500.json).

Exact paired no-basic-metadata V2 replay: 2 changes (one each direction),
+$0.09915 P&L (case-mix interval −$1.79 to +$2.12). All 500 delivered
signals exactly matched the registered metadata projection; one follow
and 496 genuine consecutive skips from signal 5. Successful market/history
coverage 4/500 vs full 3/500. [Verified aggregate](no-basic-metadata/native-modeling-v6-result-n500.json).

All five current Modeling arms have complete matched 500-case scores.
The two larger economic contrasts still have descriptive case-mix
intervals crossing zero; the comments arms never consumed comment evidence.
One run per condition does not isolate causal effects or repeatability.

## Analysis

The current benchmark objective is realized USD P&L. Compare it and ROI
(undefined at zero investment), gross USD investment, follow-rate difference
in percentage points, and paired flips versus full across **all matched
decisions (ZeroShot 200; Modeling 500)**. Scale the first copied buy to $1 and mirror subsequent
adds and reductions. A secondary identity comparison uses only the pairs
available before inference, irrespective of observed tool calls.

The paired percentile intervals resample mints with replacement 10,000
times (seed 42), keeping both arms together. Normalize dollar totals back
to the matched task's case count, recompute each ROI as total P&L / total invested, and report
valid denominators and leave-one-mint influence. These are descriptive,
unadjusted case-mix intervals, not model-repeat uncertainty or tests of
four independent effects. Keep raw ledgers, trace files and drafts private;
only reviewed aggregate results belong in the current arm report.
