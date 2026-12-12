# Codex + GPT-6.3 Astra (Medium)

This arm reuses the [Codex integration](../codex-sdk+GPT-6-Luna-Medium/agent/),
including its isolated role sandboxes, offline tools and shared 300-second case
deadline. The SDK stays at 0.174.0. Only Astra uses native CLI 0.177.3 for the
new model catalog. Report this CLI difference when comparing with older arms:
such comparisons do not isolate the model alone.

Install the [task environment](../../../tasks/copy_trading/) and, from the
repository root on native Linux, run:

```sh
npm ci --prefix benchmarks/copy_trading
npm install --ignore-scripts --prefix "$HOME/.local/lib/codex-cli/0.177.3" @openai/codex@0.177.3
arm=benchmarks/copy_trading/codex-sdk+GPT-6.3-Astra-Medium
node "$arm/cli.mjs"
"$arm/run.sh" --dataset /path/to/dataset --seed 42 --count 200 --paper-only --preview
```

Set `PYTHON` to the task interpreter if needed. An explicit
`MEMEBENCH_CODEX_BIN` must point to the native 0.177.3 executable, not a
JavaScript wrapper. Preview checks the queue without model calls. For a live
run, select a ChatGPT login with access to `gpt-6.3-astra` via `CODEX_HOME`,
set `MEMEBENCH_CODEX_AUTH=oauth`, then omit `--preview`. OAuth does not fall
back to API keys. Use `--offset` only to resume the same protocol.
