# Q2: How does harness choice change copy-trading decisions?

## Historical Harbor relay-v2 comparison

The reviewed local native run already completed 200 ordered paper-cohort
cases per harness, all exact GPT-6 Luna Medium through the qualified subscription
route. The canonical pinned V1 datasets, seed 42, 300-second Agent phase,
read-only evidence artifacts and replay economics match across harnesses.
The [native report](../../benchmarks/copy_trading_zeroshot/native-local-luna-medium-seed42-200.md)
keeps actual attempted costs and the owner-authorized Codex ordinal 108 recovery.
No model inference was repeated to prepare this historical comparison. The current direct-native P&L objective is a new experimental condition; its prospective verified results must not be pooled with these scores.

| Harness | Follow rate | Invested | Realized P&L | ROI |
|---|---:|---:|---:|---:|
| Simple | 38.5% (77/200) | $168.95 | +$6.60 | 3.91% |
| Pi | 52.0% (104/200) | $220.50 | +$3.35 | 1.52% |
| Codex SDK | 54.5% (109/200) | $211.11 | +$21.83 | 10.34% |

The actual paired native contrasts, second minus first, use 10,000 shared
mint-cluster bootstrap draws over the same 183 mints:
- Pi minus Simple: +13.5 pp [6.86, 20.10], 10 follow→skip / 37 skip→follow.
- Codex minus Simple: +16.0 pp [9.64, 22.45], 9 follow→skip / 41 skip→follow.
- Codex minus Pi: +2.5 pp [−4.48, 9.55], 23 follow→skip / 28 skip→follow.

All P&L and ROI intervals cross zero. These intervals reflect case mix,
not repeated-model variability; execution versions, cache state and the
owner-reviewed recovery are documented in the source report. The observed
Pi/Codex follow-rate contrasts **reverse sign** from old V9. This does not
establish causation from Harbor alone: transport, local analysis ability,
harness versions and other protocol changes co-vary. Do not pool V9 and
native receipts. [Native verified aggregates and paired intervals](native-results.json)
are separate from the historical [V9 result](results.json).

## Reproduce the native entry

The current direct-native P&L rerun uses the frozen `paper-aligned-copy-pnl-v5-zeroshot-initial-metadata` task instruction (SHA-256 `0e1c13073630b40771a4c1a2c69f49a6a7363e99f1a26b85c1f1a75b3e01969b`) for all three Harnesses; historical relay and earlier prompt results above remain separate.

```sh
cd experiments/Q2-harness-comparison
./simple-agent/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
# After authorization for fresh model work, omit --dry-run.
# The Pi and Codex SDK directories use exactly the same Harbor runner and roster contract.
```

The question fixes seed 42, 200 paper-cohort examples and 300 seconds; the
native runner owns timing, resource ceilings and complete job receipts.
It does not accept legacy queue slices or inline adapter overrides.
Actual replay for the **reviewed 600** can be repeated without inference by
running the local scorer with the original private hash-bound receipts and
the approved data mounts:

```sh
python score.py --shared /path/to/shared-v1 --examples /path/to/examples-v1 \
  --simple-job /path/to/reviewed-simple-job --pi-job /path/to/reviewed-pi-job \
  --codex-job /path/to/owner-reviewed-codex-reconciliation \
  --codex-roster /path/to/original-codex/private/roster.json > results.local.json
```

The scorer verifies the exact published batch/ledger hashes, common ordered
roster, actual model and canonical replay totals before computing mint-cluster
statistics. Use the existing Harbor Python environment (PyArrow). It is
deliberately scoped to the reviewed 600, not unreviewed new jobs. Private
receipts and row IDs remain local; no data or inference is uploaded.

## Current Modeling v6 / N500 comparison

Run the same three Harness arms with `--task copy_trading_modeling`, the
fixed Luna Medium model, full native evidence and the common v6 task
instruction. The separate seed-42 roster contains 500 chronological paper
signals, with 1,800 s fitting and a single 15,000 s live deadline for the
persistent Agent. Compare identical task mode, scope, roster, evidence and
model; fit/live time and native Harness differences remain observed outcomes.
Reuse the three **completed matching N500** mainline Luna jobs as Q2 arms
without repeating inference solely for the experiment; the same N500
Simple + Luna full-evidence job also serves Q1 and Q3. See the
[current exact cohort, prompt and evidence gate](../README.md). The
N200 comparison below is preserved historically and cannot satisfy any
N500 arm. No new paired N500 result exists until all three qualify.

```sh
for arm in simple-agent pi-agent-session codex-sdk; do
  "./$arm/run.sh" --task copy_trading_modeling --shared /path/to/shared-v1 --examples /path/to/examples-v2 --dry-run
done
python ../native_score.py --task copy_trading_modeling --question Q2 \
  --shared /path/to/shared-v1 --examples /path/to/examples-v2 \
  --job full=/private/simple --job pi=/private/pi --job codex=/private/codex
```

Use `--task copy_trading_zeroshot` with the same analyzer for current direct
v5 Q2, not the historical relay or V9 results. It reports canonical P&L,
paired flips, mint-cluster intervals and all-follow reference separately.

## Historical V9 comparison (not Harbor)

GPT-6 Luna Medium on the same 200 paper examples (seed 42), with 18 point-in-time MCP tools and a 300-second budget. All 600 selected decisions answered.

| Harness | Follow rate | Invested | Cumulative P&L | ROI |
|---|---:|---:|---:|---:|
| Simple | 9.0% (18/200) | $53.10 | +2.16 USD | 4.06% |
| Pi | 2.0% (4/200) | $6.66 | +0.31 USD | 4.68% |
| Codex | 3.0% (6/200) | $25.39 | -4.49 USD | -17.68% |

Simple follows most; Pi follows least. Codex follows more than Pi but loses money on this cohort. These results do not establish a monotonic relationship between harness sophistication and follow rate.

### Historical paired comparisons
All deltas are second harness minus first. Brackets give 95% mint-cluster bootstrap intervals.

- **Pi minus Simple:** follow rate -7.0 pp [-11.59, -2.53]; P&L -1.84 USD [-9.04, 3.99]; ROI +0.62 pp [-60.32, 68.36].
- **Codex minus Simple:** follow rate -6.0 pp [-10.66, -1.51]; P&L -6.64 USD [-23.65, 6.45]; ROI -21.74 pp [-51.97, 108.20].
- **Codex minus Pi:** follow rate +1.0 pp [-1.53, 3.92]; P&L -4.80 USD [-20.56, 6.69]; ROI -22.36 pp [-77.86, 111.05].

The follow-rate contrasts against Simple are clearer than the economic contrasts: all three P&L and ROI intervals cross zero. Small numbers of followed trades make ROI especially unstable.

### Historical scope and provenance
- Same ordered 200 examples and identical replay economics. Shared task prompts and MCP are held constant; native harness instructions, orchestration and tools are part of treatment.
- 10,000 paired bootstrap draws over 183 mint clusters, seed 42. Intervals represent case-mix uncertainty, not repeated-model variability. The three exploratory contrasts are not multiplicity-adjusted.
- Pi/Codex cases 1–5 ran at d73c187 and cases 6–200 at 077cc43. The early Pi 64-turn cap and Codex 2.5-second reserve were not reached: at most nine total requests and 39.31 seconds. Original execution receipts remain intact.
- One execution error per arm was replaced by a successful same-protocol attempt. The comparison describes selected valid decisions, not uncorrected run reliability.

The selected results and original protocol details are in the [Simple](../../benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/v9-paper-seed42-200/report.md), [Pi](../../benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/v9-paper-seed42-200/report.md), and [Codex](../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/v9-paper-seed42-200/report.md) reports. The historical comparison reuses those official V9 200-case results; no inference was repeated. It is distinct from the native analysis above. The validated aggregate and interval values are in [results.json](results.json).

## Historical verified native Modeling v6 / N200 comparison (600 decisions)

The three earlier complete N200 core runs were independently replayed and paired
on the separate 200-case Modeling roster (ordered identity SHA-256
`8e47e6f32f31feaaa30f285ad1322a2263e11f29ebb33689490d204d6cce24f2`,
fit cutoff `2024-10-17T14:43:57.963000+00:00`). All 600 decisions are actual
accepted chronological submissions; none are imputed. No inference was
repeated for this analysis. These archived receipts and scores are not the
current N500 comparison, and must not be mixed with replacement arms.

| Harness (requested Luna Medium) | Followed | Capital | Realized P&L | ROI | Actual fit+live / signal |
| --- | ---: | ---: | ---: | ---: | ---: |
| Simple | 0/200 (0%) | $0.00 | $0.00 | undefined | 3.391 s |
| Pi | 15/200 (7.5%) | $23.40 | −$1.89 | −8.08% | 3.684 s |
| Codex SDK | 5/200 (2.5%) | $5.00 | +$2.05 | +40.90% | 1.658 s |
| All-follow reference (no model) | 200/200 (100%) | $333.83 | +$53.49 | +16.02% | — |

All-follow is the deterministic same-roster economic reference, not an
additional Harness run. All three observations are below its total P&L.
Simple explicitly skipped every signal; its ROI is undefined. Codex SDK's
wire-level returned model is unknown (requested exact Luna Medium), while
Simple and Pi returned Luna. Do not infer a returned model from a request.

Paired contrasts are second minus first, with 10,000 shared bootstrap draws
(seed 42) over 185 mint clusters; intervals are descriptive 95% case-mix
intervals, not independent model-repeat uncertainty:

| Contrast | Follow-rate difference (pp) | P&L difference (USD) | ROI difference (pp) | Follow→skip / skip→follow |
| --- | ---: | ---: | ---: | ---: |
| Pi − Simple | +7.5 [4.02, 11.39] | −1.89 [−6.53, +2.42] | undefined | 0 / 15 |
| Codex − Simple | +2.5 [0.50, 4.93] | +2.05 [−1.20, +7.64] | undefined | 0 / 5 |
| Codex − Pi | −5.0 [−9.09, −1.46] | +3.94 [−1.79, +11.10] | +48.98 [−25.85, +169.77] | 13 / 3 |

All P&L intervals cross zero. ROI is unstable at very low investment; the
Codex-minus-Pi ROI interval has 9,932/10,000 valid draws and contrasts against
Simple have none. This is one observation per Harness, not a ranking or a
causal assertion about Harness sophistication. Independent Q4 repetitions are
required to characterize repeat variability.

Sources: Simple `0179fcd`, Pi `4443499`, Codex `77b762b`. Exact v6
progressive/keyset evaluator code and the common prompt/initial metadata
proof are unchanged across these commits. The runtime provenance separately
records the effective Modeling service overlay and common MCP image source;
intervening commits add documentation/results/license notice and a Simple-only
interrupted-turn recovery change, not an altered evaluator or Codex protocol.
All runs use the allocated shared MCP and a separate ZeroShot peer lane; peer
workload/cache conditions vary, so the observed timing is not an isolated
same-load performance estimate. No claim is made that all tooling or native
Harness behavior is identical, since Harness choice is the treatment.

[Exact aggregate and paired statistics](native-modeling-results.json), SHA-256
`c5aa6a0965a9b76d9a0220d23a6df72164af8c600b9ead04d7f54f52b2fde6d2`.
The analyzer SHA-256 is `b759ecc73141667113e0e2444cd3fe09a5dc8cad675d1570e9e056d4285a3984`.
Only aggregate provenance and the existing reporting structure of ordinal-level
influence diagnostics are published; raw sample IDs, ledgers and traces remain
private. The three per-Harness benchmark reports are referenced rather than
creating a fourth leaderboard point.
