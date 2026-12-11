# Q1: Which MCP information changes copy-trading decisions?

Use Simple + GPT-6 Luna (Medium) on the same V8 paper-only queue
(seed `42`, 200 cases) with the revised prompts and all 18 tool schemas.
The full-information control uses the standard runner. Each ablation masks
one category after the canonical timestamp/block, role and privacy checks and
before the model receives the reply or its citation choices. All other tool
data, prompts, budgets and decision protocol remain fixed.

| Arm | Information masked |
| --- | --- |
| `full` | None |
| `no-identity-text` | Name, ticker, description, textual social links and name-change flag; retains structural metadata |
| `no-comments` | Reply pages and comment-bot aggregates, including pagination/counts |
| `no-derived-finance` | Market summary, entry-relative metrics, wallet performance/position summaries and OHLCV/chart, retaining basic lifecycle facts, entry facts, raw history and the original timing gate |
| `no-basic-metadata` | Launch and graduation facts, creator/pool identifiers and structural metadata flags in direct metadata, market and timing outputs |

The treatment tests the contribution of *provided* evidence, not whether
models can infer similar facts from remaining sources. In particular, raw
history, the decision-time entry and address are retained. A field already
unavailable under the point-in-time policy is not restored for the control;
if a category is wholly absent, report it as not testable on this cohort.
Check availability before committing a model budget. Exposure and any
runtime errors must be reviewed locally before interpreting results.

Preview and run with the [Simple runner's prerequisites and Pi login](../../benchmarks/copy_trading/simple-agent+GPT-6-Luna-Medium/agent/README.md).
Keep the clean source commit fixed and interleave small matched slices across
arms where practical. The full control should be run in the same window;
older runs are useful references, not a contemporaneous control.

```sh
cd experiments/Q1-mcp-ablation
umask 077
mkdir -p log
./full/run.sh /path/to/v8 --preview
./full/run.sh /path/to/v8 > log/full.jsonl 2> log/full.stderr
# Repeat using each selected arm name; use --offset / --stop-offset to resume.
python score.py /path/to/v8 log > results.local.json
```

The scorer requires 200 eligible paired cases per selected arm. Timeouts
count as skips in the replay, and execution errors must be resolved before
scoring. Report follow rate, gross dollars invested, total realized P&L and
ROI (undefined for zero investment), plus the same-question decision flips.
Scale the first copied buy to $1 and follow proportional adds/reductions.
Do not compare ROI alone when one arm barely trades. Keep raw logs private.

Each arm directory contains its configuration and entry point. Keep draft
aggregates in `results.local.json`; publish the reviewed question table as
`results.json` after scoring.
