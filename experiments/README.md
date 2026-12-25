# Paper experiments

These are question-specific experiments for the MemeBench paper, separate from
the benchmark ranking and release configurations in [benchmarks/](../benchmarks/).
Current Q1–Q3 run entries reuse the native Harbor ZeroShot launcher for the
seed-42, 200-example paper cohort in the split V1 releases. Q4 reuses the
same native launcher for both ZeroShot and Modeling.

| Question | Controlled comparison | Native status |
| --- | --- | --- |
| [Q1: MCP information ablation](Q1-mcp-ablation/) | Keep Simple + Luna fixed; mask one evidence category at a time. | All five native profiles configured, including four evaluator-side masks. Current direct-P&L formal reruns are separate from historical results. |
| [Q2: Harness comparison](Q2-harness-comparison/) | Keep Luna, task prompts, evidence and the cohort fixed; change the harness. | Three native profiles; the earlier reviewed 600-answer cohort is preserved separately. Reuse exact matched current controls. |
| [Q3: Model comparison](Q3-model-comparison/) | Keep Simple, task prompts, full evidence and the cohort fixed; change the model. | Luna native; Sol/Astra structural route tests passed, pending actual exact-model qualification. |
| [Q4: Repeatability](Q4-repeatability/) | Run the same frozen model, Harness and task three independent times; measure agreement and economic variation. | Six Luna combinations, native entries and paired analysis; new repetitions follow the current core and Q1–Q3. |

Historical reviewed `results.json` files remain their original non-Harbor V9
evidence. Q2 has a separate reviewed [native-results.json](Q2-harness-comparison/native-results.json).
No numerical result from one execution protocol is silently relabelled as
another. Query-specific logs, usage, decision ledgers and raw comparison
receipts stay in ignored local storage. Current entry options:
`--shared PATH --examples PATH --dry-run` (optional `--jobs-dir PATH`).
The two V1 inputs are currently private; a fork alone grants no access to them.
See [native resources and evidence rules](../tasks/_harbor/README.md).
