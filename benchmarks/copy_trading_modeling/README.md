# Copy Trading Modeling benchmark runs

The [task](../../tasks/copy_trading_modeling/README.md) draws a seeded time split, fits once for up to 30 minutes, then evaluates N chronological signals in a shared 30 × N second live window. One Agent and its local fitted state persist throughout.

| Harness | Model | Entry |
| --- | --- | --- |
| Simple Agent | GPT-6 Luna, medium | [run](simple-agent+GPT-6-Luna-Medium/run.sh) |
| Pi Agent Session | GPT-6 Luna, medium | [run](pi-agent-session+GPT-6-Luna-Medium/run.sh) |
| Codex SDK | GPT-6 Luna, medium | [run](codex-sdk+GPT-6-Luna-Medium/run.sh) |

Default `--seed 42 --size 200 --paper-sample` (use `--no-paper-sample` for all eligible post-cutoff cases); use `--dry-run` to validate the private roster without inference. The earlier Codex CLI and Antigravity CLI configurations are not yet qualified on this revised native Modeling protocol. See the [shared Harbor infrastructure](../../tasks/_harbor/README.md) and [Modeling task](../../tasks/copy_trading_modeling/README.md) for data and runtime setup.
