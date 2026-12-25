# Paper experiments

These are question-specific experiments for the MemeBench paper, separate from
the benchmark ranking and release configurations in [benchmarks/](../benchmarks/).
Q1–Q4 reuse the native Harbor launcher for **both** tasks: v5 ZeroShot and v6
Modeling, each with its own seed-42, 200-example paper roster in the split V1
releases. Never pool their decisions, scores, or time budgets.

| Question | Controlled comparison | Native status |
| --- | --- | --- |
| [Q1: MCP information ablation](Q1-mcp-ablation/) | Keep Simple + Luna fixed; mask one evidence category at a time. | Five profiles per task, including four evaluator-side treatments. Modeling masks the supplied evidence during fit and live; raw local modeling remains available. |
| [Q2: Harness comparison](Q2-harness-comparison/) | Keep Luna, task prompts, evidence and the cohort fixed; change the harness. | Three native profiles per task. Reuse the exact matched full control within each task, not the earlier relay cohort. |
| [Q3: Model comparison](Q3-model-comparison/) | Keep Simple, task prompts, full evidence and the cohort fixed; change the model. | Three profiles per task; Luna controls and Sol/Astra require exact native model receipts. |
| [Q4: Repeatability](Q4-repeatability/) | Run the same frozen model, Harness and task three independent times; measure agreement and economic variation. | Six Luna combinations, native entries and paired analysis; new repetitions follow the current core and Q1–Q3. |

Historical reviewed `results.json` files remain their original non-Harbor V9
evidence. Q2 has a separate reviewed [native-results.json](Q2-harness-comparison/native-results.json).
No numerical result from one execution protocol is silently relabelled as
another. Query-specific logs, usage, decision ledgers and raw comparison
receipts stay in ignored local storage. Current entry options:
`--task copy_trading_zeroshot|copy_trading_modeling --shared PATH --examples PATH --dry-run`
(optional `--jobs-dir PATH`). ZeroShot remains the default.
The two V1 inputs are currently private; a fork alone grants no access to them.
See [native resources and evidence rules](../tasks/_harbor/README.md).

Each mode has 9 unique arms for Q1–Q3: five Q1 arms, two additional Q2
Harness arms and two additional Q3 model arms. The same exact Simple + Luna
full control can be reused across these three questions within a mode:
18 unique arms / 3,600 scored decisions across both modes. Q4 remains
separate independent repetitions. The current Q3 design is Luna/Sol/Astra;
additional core model profiles are not silently added to an old comparison.

Use `native_score.py --task copy_trading_modeling --question Q1|Q2|Q3 --job
ARM=PATH ...` to replay completed Modeling arms and paired contrasts, or
`--task copy_trading_zeroshot` for that cohort. The trusted native receipt,
model identity, exact history and evidence treatment, ordered row binding,
canonical score, and all-follow reference are checked separately for each
mode. Modeling incomplete/late runs do not receive an imputed score.
