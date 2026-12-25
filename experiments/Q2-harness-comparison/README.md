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
