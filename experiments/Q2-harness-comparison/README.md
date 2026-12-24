# Q2: Do different harnesses follow fewer trades?

GPT-6 Luna Medium on the same 200 paper examples (seed 42), with 18 point-in-time MCP tools and a 300-second budget. All 600 selected decisions answered.

| Harness | Follow rate | Invested | Cumulative P&L | ROI |
|---|---:|---:|---:|---:|
| Simple | 9.0% (18/200) | $53.10 | +2.16 USD | 4.06% |
| Pi | 2.0% (4/200) | $6.66 | +0.31 USD | 4.68% |
| Codex | 3.0% (6/200) | $25.39 | -4.49 USD | -17.68% |

Simple follows most; Pi follows least. Codex follows more than Pi but loses money on this cohort. These results do not establish a monotonic relationship between harness sophistication and follow rate.

## Paired comparisons
All deltas are second harness minus first. Brackets give 95% mint-cluster bootstrap intervals.

- **Pi minus Simple:** follow rate -7.0 pp [-11.59, -2.53]; P&L -1.84 USD [-9.04, 3.99]; ROI +0.62 pp [-60.32, 68.36].
- **Codex minus Simple:** follow rate -6.0 pp [-10.66, -1.51]; P&L -6.64 USD [-23.65, 6.45]; ROI -21.74 pp [-51.97, 108.20].
- **Codex minus Pi:** follow rate +1.0 pp [-1.53, 3.92]; P&L -4.80 USD [-20.56, 6.69]; ROI -22.36 pp [-77.86, 111.05].

The follow-rate contrasts against Simple are clearer than the economic contrasts: all three P&L and ROI intervals cross zero. Small numbers of followed trades make ROI especially unstable.

## Scope and provenance
- Same ordered 200 examples and identical replay economics. Shared task prompts and MCP are held constant; native harness instructions, orchestration and tools are part of treatment.
- 10,000 paired bootstrap draws over 183 mint clusters, seed 42. Intervals represent case-mix uncertainty, not repeated-model variability. The three exploratory contrasts are not multiplicity-adjusted.
- Pi/Codex cases 1–5 ran at d73c187 and cases 6–200 at 077cc43. The early Pi 64-turn cap and Codex 2.5-second reserve were not reached: at most nine total requests and 39.31 seconds. Original execution receipts remain intact.
- One execution error per arm was replaced by a successful same-protocol attempt. The comparison describes selected valid decisions, not uncorrected run reliability.

The selected results and original protocol details are in the [Simple](../../benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/v9-paper-seed42-200/report.md), [Pi](../../benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/v9-paper-seed42-200/report.md), and [Codex](../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/v9-paper-seed42-200/report.md) reports. The comparison reuses those official 200-case results; no inference was repeated. Historical results are excluded. The validated aggregate and interval values are in [results.json](results.json).

## Reproduce on a single pinned checkout

Each harness directory contains the pinned configuration and a run entry
that reuses the official benchmark launcher. With the [pinned release](../../tasks/copy_trading_zeroshot/README.md#release-check) and
subscription login:

```sh
cd experiments/Q2-harness-comparison
umask 077
mkdir -p log
./simple-agent/run.sh /path/to/mounted-data --preview
./simple-agent/run.sh /path/to/mounted-data > log/simple-agent.jsonl
# Repeat for pi-agent-session and codex-sdk.
python score.py /path/to/mounted-data log > results.local.json
```

`results.json` is the reviewed comparison, not the output of a partial rerun.
Keep per-case ledgers, logs and usage local.
