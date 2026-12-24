# Q3: Does model choice change the follow rate?

Compare GPT-6 Luna, GPT-6.2 Sol and GPT-6.3 Astra, all at Medium.
Keep the Simple agent, revised task prompts and the full set of 18 point-in-time
MCP tools fixed. Use the same [pinned](../../tasks/copy_trading_zeroshot/README.md#release-check) paper-only queue, seed 42, 200 cases, a
300-second case budget and the same personal subscription OAuth login.
No web search. Q1 changes the evidence; Q3 leaves it intact.

| Arm | Exact model | Reasoning |
| --- | --- | --- |
| `luna` | `gpt-6-luna` | Medium |
| `sol` | `gpt-6.2-sol` | Medium |
| `astra` | `gpt-6.3-astra` | Medium |

Astra must be enabled for the subscription before the live comparison. Use a
single contemporaneous run window if possible; interleave matching queue slices
and record the timings and source commit. Older 6.2 Astra or old-tool Sol results
are not substitutes. Report how the three configured models rank on this task;
a difference in follow rate is neither a quality score nor evidence of a general
relationship between model capability and trading behavior.

```sh
cd experiments/Q3-model-comparison
umask 077
mkdir -p log
./astra/run.sh /path/to/mounted-data --preview
./luna/run.sh /path/to/mounted-data > log/luna.jsonl 2> log/luna.stderr
# Repeat for sol and astra with the same dataset and environment.
python score.py /path/to/mounted-data log > results.local.json
```

Use the [Simple runner's prerequisites and Pi OAuth login](../../benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/README.md).
The scorer validates each ledger against the same 200 IDs, reports follow rate,
gross invested, cumulative P&L, ROI and paired decision flips versus Luna.
Timeouts count as skips and execution errors must be repaired before scoring.
Publish reviewed aggregates as `results.json`; keep generated drafts and logs local.

Each arm directory contains its configuration and entry point. Keep draft
aggregates in `results.local.json`; publish the reviewed question table as
`results.json` after scoring.

## Matched V9 results

The original three-model comparison covers the same 200 paper cases in each
arm. It reuses verified Simple leaderboard submissions; there were no model
calls for this analysis. Terra was added later and is outside this comparison.

| Model · Medium | Followed | Capital | Replay P&L | ROI |
| --- | ---: | ---: | ---: | ---: |
| Luna | 18/200 (9%) | $53.10 | $+2.16 | 4.06% |
| Sol | 27/200 (13.5%) | $62.65 | $+0.63 | 1.00% |
| Astra | 42/200 (21%) | $95.32 | $+20.92 | 21.95% |

Follow rate rose across Luna, Sol and Astra on this cohort. Astra followed
12 percentage points more often than Luna (95% mint-cluster interval
+5.58 to +18.45 pp); Sol minus Luna was +4.5 pp (−0.51 to +9.74 pp).
This is a result for these model configurations, not a general relationship
between capability and trading behavior.

The three pairwise P&L intervals include zero. Astra's observed +$18.77
advantage over Luna is concentrated: excluding the two largest positive
per-case contributions in a post hoc sensitivity makes the contrast −$0.47.
This sensitivity does not change official scores.

[Results and paired intervals](results.json) use 10,000 shared bootstrap draws
over 183 token mints, seed 42. The unadjusted intervals measure case-mix
uncertainty, not repeated model-run variability. Execution windows differed.
The published selections use 1 Luna, 18 Sol and 4 Astra same-protocol repairs;
all 600 selected decisions answered. This analysis is not an uncorrected
reliability comparison. The JSON links each result and its source provenance.
