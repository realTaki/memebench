# Paper experiments

These are question-specific experiments for the MemeBench paper, separate
from the final benchmark ranking and release configurations in [benchmarks/](../benchmarks/).

| Question | Controlled comparison |
| --- | --- |
| [Q1: MCP information ablation](Q1-mcp-ablation/) | Keep Simple + Luna and the revised prompts fixed; mask one category of evidence at a time. |
| [Q2: Harness comparison](Q2-harness-comparison/) | Keep Luna, task prompts, MCP and the cohort fixed; change the harness. |
| [Q3: Model comparison](Q3-model-comparison/) | Keep Simple, task prompts, full MCP and the cohort fixed; change the model. |

Each question has one directory per configuration with `config.json` and
`run.sh`, and one reviewed `results.json` for the question when complete.
Put detailed logs, usage and raw decision ledgers in ignored local storage.
