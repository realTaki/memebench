# MEMEBench tasks

- [`copy_trading/`](copy_trading/README.md): modern MEMEBench task and its multi-tool reference agent.
- [`copy_trading_original/`](copy_trading_original/README.md): paper-format task and its separate agent with one original tool per role.
- `shared/`: runtime used by both tasks. `core.py` issues decisions, binds point-in-time evidence, and keeps labels in the trusted evaluator. `prompts.py` holds the pinned paper role instructions, templates, and model response schemas. Tool registries and agent entry points live with their tasks.
