# Q3: Does model choice change the follow rate?

Compare GPT-6 Luna, GPT-6.2 Sol and GPT-6.3 Astra, all at Medium.
Keep the Simple agent, revised task prompts and the full set of 18 point-in-time
MCP tools fixed. Use the same [pinned](../../tasks/copy_trading/README.md#release-check) paper-only queue, seed 42, 200 cases, a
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

Use the [Simple runner's prerequisites and Pi OAuth login](../../benchmarks/copy_trading/simple-agent+GPT-6-Luna-Medium/agent/README.md).
The scorer validates each ledger against the same 200 IDs, reports follow rate,
gross invested, cumulative P&L, ROI and paired decision flips versus Luna.
Timeouts count as skips and execution errors must be repaired before scoring.
Publish reviewed aggregates as `results.json`; keep generated drafts and logs local.

Each arm directory contains its configuration and entry point. Keep draft
aggregates in `results.local.json`; publish the reviewed question table as
`results.json` after scoring.
