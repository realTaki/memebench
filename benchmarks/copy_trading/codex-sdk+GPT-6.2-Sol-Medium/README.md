# Codex SDK + GPT-6.2 Sol

This arm uses the same [Codex SDK agent](../codex-sdk+GPT-6-Luna-Medium/agent/),
tools and role protocol as the Luna arm, with `gpt-6.2-sol` and `medium`
reasoning. Its `config.json` is the run configuration, not a completed score.

Install the [task dependencies](../../../tasks/copy_trading/) and the shared
locked Node dependencies:

```sh
npm ci --prefix benchmarks/copy_trading
arm=benchmarks/copy_trading/codex-sdk+GPT-6.2-Sol-Medium
"$arm/run.sh" --dataset /path/to/dataset --seed 42 --count 200 --paper-only --preview
"$arm/run.sh" --dataset /path/to/dataset --seed 42 --count 200 --paper-only
```

Preview makes no model calls. Live execution uses the existing Codex OAuth
login selected by `CODEX_HOME` (default `~/.codex`); the account must expose
`gpt-6.2-sol`. This arm has no API-key fallback. Set `PYTHON` for your task
environment if needed. Run from the repository root on native Linux with the
sandbox prerequisites in the shared agent instructions.

Use the same dataset version, seed, count and paper filter across model arms.
For resumption keep `--count 200` and set `--offset` to the already processed
queue prefix. Save per-item output and usage locally in ignored files.
