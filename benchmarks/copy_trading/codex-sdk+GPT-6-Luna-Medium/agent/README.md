# Codex SDK agent

MEMEBench owns the adapter; inference uses the upstream [OpenAI Codex SDK](https://github.com/openai/codex/tree/main/sdk/typescript). In historical Batch01 the parent had to call `delegate_specialists` once. Coin, wallet and timing specialists ran concurrently; each had its own MCP tools, evidence citations and native scratch directory. The parent weighed all three reports and returned one Boolean. A positive source-cash-flow prediction is a simulated **follow** in the legacy comparator.

`orchestrate.mjs` is the historical four-turn state machine. `mcp_gate.py` serves the original bounded tool registry and evidence projection; `adapter.mjs` keeps the thread options, role table and token checks used by that run. `launcher.mjs` preserves the named native sandbox and preflight; its argument wrapper explicitly sets the CLI options. `run.mjs` replaces the original batch lease/identity plumbing with today's task input. A new seeded sample or a different SDK/CLI is a new run.

### Run

Use Linux and Node.js 22.19+, and install the shared locked dependencies with `npm ci --prefix benchmarks/copy_trading`. The lockfile pins the official Codex SDK and bundled CLI to 0.174.0. Set `PYTHON` if your task/MCP dependencies are in a separate Python environment. The adapter uses your existing ChatGPT Codex login (or your selected `CODEX_HOME`); use `npm exec --prefix benchmarks/copy_trading -- codex login` if needed. To use a different native CLI, set `MEMEBENCH_CODEX_BIN` and record the version for comparisons.

```sh
arm=benchmarks/copy_trading/codex-sdk+GPT-6-Luna-Medium
"$arm/run.sh" --dataset . --seed 42 --count 10 --paper-only --preview
"$arm/run.sh" --dataset . --seed 42 --count 10 --paper-only
```

Native tools require a fresh scratch directory, no readable dataset, task source, or credential files and an isolated network namespace. Each role must pass the native sandbox preflight before inference; a host without these capabilities stops. MCP bridges are trusted local controllers.
