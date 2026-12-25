# Copy Trading Modeling benchmark runs

The [task](../../tasks/copy_trading_modeling/README.md) draws a seeded time split, fits once for up to 30 minutes, then evaluates N chronological signals in a shared 30 × N second live window. One Agent and its local fitted state persist throughout.

| Harness | Model | Entry |
| --- | --- | --- |
| Simple Agent | GPT-6 Luna, medium | [run](simple-agent+GPT-6-Luna-Medium/run.sh) |
| Pi Agent Session | GPT-6 Luna, medium | [run](pi-agent-session+GPT-6-Luna-Medium/run.sh) |
| Codex SDK | GPT-6 Luna, medium | [run](codex-sdk+GPT-6-Luna-Medium/run.sh) |

Default `--seed 42 --size 200 --paper-sample` (use `--no-paper-sample` for all eligible post-cutoff cases); use `--dry-run` to validate the private roster without inference. The earlier Codex CLI and Antigravity CLI configurations are not yet qualified on this revised native Modeling protocol. See the [shared Harbor infrastructure](../../tasks/_harbor/README.md) and [Modeling task](../../tasks/copy_trading_modeling/README.md) for data and runtime setup.


## Completed dynamic v6 runs

| Harness / model | Scored | Followed | P&L | ROI | Report |
| --- | ---: | ---: | ---: | ---: | --- |
| Simple Agent / GPT-6 Luna Medium | 200 | 0 | $0.00 | N/A (no capital) | [Report](native-direct-pnl-v6-dynamic-simple-seed42-200.md) · [Aggregate](native-direct-pnl-v6-dynamic-simple-seed42-200.json) |

Modeling v6 uses progressive as-of visibility with chronological keyset history pagination. This completed group is distinct from all retired conditions and from ZeroShot. All-follow reference remains separate.

## Retired fixed-T executions

The owner retired the following completed groups on 2026-12-25. The live-stage history interface remained fixed at the fit cutoff T instead of advancing to each current signal time t; the scores are not valid for the intended Modeling comparison. Their published result files and independent private evidence were removed. Existing Git history was not rewritten. The deterministic all-follow reference remains unaffected.

| Retired condition | Job ID suffix | Execution commit |
| --- | --- | --- |
| Relay Simple | `a2a6160f17a0` | `1045f37a` |
| Native direct profit-sign Simple | `c1eb6c00bb6e` | `fb900058` |
| Native direct profit-sign Pi | `e98b62b8175b` | `274127ba` |
| Native direct profit-sign Codex | `3d2df39a411b` | `c3bb2a78` |
| Native direct P&L v2 Simple | `6fdf1958c944` | `69217e8` |
| Native direct P&L v3 Simple | `b37fef45ec4b` | `d84f812` |

Previous result-document commits: `e090378`, `a27688e`, `6e7231a`. Do not use these retired results as controls or pool them into subsequent dynamically bounded Modeling runs.

## Retired progressive-history v4 execution

The owner retired the completed Simple Agent dynamic v4 group on 2026-12-25
because the initial signal was missing direct token name/symbol metadata and
MCP was to be revised under the updated data standard before repeating the
experiment. Its job identifier was `2c182491977c` and execution source
`2aa8d21084a1d8d0d3016f5c4d9f5f3e185d54fc`. The published report and point,
and this group's independent private artifacts, were removed. Git history
was not rewritten; do not use this retired condition as a scored control.
