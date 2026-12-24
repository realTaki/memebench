# Paper experiments

These are question-specific experiments for the MemeBench paper, separate from
the benchmark ranking and release configurations in [benchmarks/](../benchmarks/).
Current run entries call the existing native Harbor ZeroShot launcher directly
for the fixed seed-42, 200-example paper cohort in the split V1 releases.

| Question | Controlled comparison | Native status |
| --- | --- | --- |
| [Q1: MCP information ablation](Q1-mcp-ablation/) | Keep Simple + Luna fixed; mask one evidence category at a time. | Full control available; four masked arms blocked pending evaluator-side projection. |
| [Q2: Harness comparison](Q2-harness-comparison/) | Keep Luna, task prompts, evidence and the cohort fixed; change the harness. | Reviewed 600 native answers; matched analysis reuses exact receipts without inference. |
| [Q3: Model comparison](Q3-model-comparison/) | Keep Simple, task prompts, full evidence and the cohort fixed; change the model. | Luna native; Sol/Astra structural dry-run only until the exact model route qualifies. |

Historical reviewed `results.json` files remain their original non-Harbor V9
evidence. Q2 has a separate reviewed [native-results.json](Q2-harness-comparison/native-results.json).
No numerical result from one execution protocol is silently relabelled as
another. Query-specific logs, usage, decision ledgers and raw comparison
receipts stay in ignored local storage. Current entry options:
`--shared PATH --examples PATH --dry-run` (optional `--jobs-dir PATH`).
See [native resources and evidence rules](../tasks/_harbor/README.md).
