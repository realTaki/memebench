# Q2: Do different harnesses follow fewer trades?

Compare Simple, Pi and Codex SDK on the same ordered 200 paper cases
(seed 42) using GPT-6 Luna Medium, the revised Copy Trading task prompts and
18 point-in-time MCP tools. All three use subscription OAuth and a 300-second
case budget. Agent-local instructions, orchestration and native runtime behavior
are part of the harness treatment. Web search is disabled.

## Historical comparison (version 8)

These figures predate verified issuance identities. The [source commit](https://github.com/realTaki/memebench/commit/cb34f593719fd6e2aa91265a8f89a97aed941055)
and original dataset are required for archival work. Keep these aggregates
separate from new runs.

| Harness | Follow rate | Gross invested | Cumulative P&L | ROI |
| --- | ---: | ---: | ---: | ---: |
| Simple | 5.5% | $29.14 | -$6.00 | -20.58% |
| Pi | 1.5% | $3.00 | -$0.23 | -7.55% |
| Codex SDK | 0.5% | $1.00 | +$0.06 | 5.93% |

On this cohort the follow rate decreases from Simple to Pi to Codex SDK.
This is a comparison of three harness configurations, not a measured scale of
harness quality or evidence that richer harnesses generally follow less.
The SDK positive ROI comes from just one followed case; it is not a reliable
advantage in cumulative returns.

The first copied buy is scaled to $1, with proportional additions and
reductions. ROI divides total replay P&L by gross dollars invested.
Two SDK execution errors were repaired under the same protocol before scoring.
Treatment provenance and exact aggregate values are in [results.json](results.json).

## Run the current comparison

Each harness directory contains the pinned configuration and a run entry
that reuses the official benchmark launcher. With the [pinned release](../../tasks/copy_trading/README.md#release-check) and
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
