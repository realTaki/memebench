# Pi Agent Session · GPT-6.3 Astra · Medium

This arm uses the same [Pi session adapter](../pi-agent-session+GPT-6-Luna-Medium/adapter.mjs), coordinator, three specialists, canonical MCP evidence, and private memory scratch as the Luna arm. Only the model changes to `gpt-6.3-astra`; reasoning stays `medium`. `config.json` defines the treatment and contains no measured results yet.

## Run

Install the repository Python dependencies and the pinned Node dependencies as documented in the [Pi adapter guide](../pi-agent-session+GPT-6-Luna-Medium/README.md). Use your own Pi `openai-codex` OAuth login; your account must support the exact model. This arm requires OAuth and rejects API-key mode. If the pinned catalog lacks the 6.3 entry, Pi reuses only the 6.2 Astra transport metadata. Every request still targets `gpt-6.3-astra` at medium effort; there is no model fallback. Pi reads `$PI_CODING_AGENT_DIR/auth.json` or `~/.pi/agent/auth.json`, independently of Codex's `CODEX_HOME`.

From the repository root:

```sh
npm ci --prefix benchmarks/copy_trading
export MEMEBENCH_PI_AUTH_MODE=oauth
export PYTHON="$(command -v python)"
arm='benchmarks/copy_trading/pi-agent-session+GPT-6.3-Astra-Medium'
node benchmarks/copy_trading/pi-agent-session+GPT-6-Luna-Medium/adapter.mjs --self-test gpt-6.3-astra
"$arm/run.sh" --dataset "$DATASET" --seed 42 --paper-only --count 200 --preview
"$arm/run.sh" --dataset "$DATASET" --seed 42 --paper-only --count 200 --case-timeout 300
```

The self-test uses real Pi sessions and synthetic MCP tools with a scripted provider, and needs no credentials or model requests. Preview prints the selected queue without inference. The last command makes live requests using the operator's Pi OAuth subscription; verify the workspace before launching. Keep dataset, seed, count and paper filter fixed across arms; resume with `--offset N`. Capture decisions, usage and fine logs locally under an ignored output directory.
