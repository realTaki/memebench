# Pi Agent Session · GPT-6.2 Sol · Medium

This arm uses the same [Pi session adapter](../pi-agent-session+GPT-6-Luna-Medium/adapter.mjs), coordinator, three specialists, canonical MCP evidence, and private memory scratch as the Luna arm. Only the model changes to `gpt-6.2-sol`; reasoning stays `medium`. `config.json` defines the treatment and contains no measured results yet.

## Run

Install the repository Python dependencies and the pinned Node dependencies as documented in the [Pi adapter guide](../pi-agent-session+GPT-6-Luna-Medium/README.md). Use your own Pi `openai-codex` OAuth login; the installed catalog and account must support the exact model. Pi reads `$PI_CODING_AGENT_DIR/auth.json` or `~/.pi/agent/auth.json`, independently of Codex's `CODEX_HOME`.

From the repository root:

```sh
npm ci --prefix benchmarks/copy_trading
export PYTHON="$(command -v python)"
arm='benchmarks/copy_trading/pi-agent-session+GPT-6.2-Sol-Medium'
node benchmarks/copy_trading/pi-agent-session+GPT-6-Luna-Medium/adapter.mjs --self-test gpt-6.2-sol
"$arm/run.sh" --dataset "$DATASET" --seed 42 --paper-only --count 200 --preview
"$arm/run.sh" --dataset "$DATASET" --seed 42 --paper-only --count 200 --case-timeout 300
```

The self-test uses real Pi sessions and synthetic MCP tools with a scripted provider, and needs no credentials or model requests. Preview prints the selected queue without inference. The last command makes live requests using the operator's Pi OAuth subscription; verify the workspace before launching. Keep dataset, seed, count and paper filter fixed across arms; resume with `--offset N`. Capture decisions, usage and fine logs locally under an ignored output directory. For explicit paid API mode, set `MEMEBENCH_PI_AUTH_MODE=api-key` and inject `OPENAI_API_KEY`, as described in the [Pi adapter guide](../pi-agent-session+GPT-6-Luna-Medium/README.md#authentication). The exact model stays `gpt-6.2-sol` and effort stays `medium`; API entitlement is checked by the provider when a run is separately authorized. Authentication modes never switch automatically.
