# Paper experiments

These are question-specific experiments for the MemeBench paper, separate from
the benchmark ranking and release configurations in [benchmarks/](../benchmarks/).
Q1–Q4 reuse the native Harbor launcher for **both** tasks, with separate
seed-42 paper rosters: **v5 ZeroShot N200** (the pinned V1 task release) and
**v6 Modeling N500** (the verified official V2 task dataset).
Modeling fits for 1,800 seconds and then has one shared
15,000-second chronological live window; ZeroShot remains 300 seconds per
independent question. Never pool their decisions, scores, or time budgets.

| Question | Controlled comparison | Native status |
| --- | --- | --- |
| [Q1: MCP information ablation](Q1-mcp-ablation/) | Keep Simple + Luna fixed; mask one evidence category at a time. | Five profiles per task, including four evaluator-side treatments. Modeling masks the supplied evidence during fit and live; raw local modeling remains available. |
| [Q2: Harness comparison](Q2-harness-comparison/) | Keep Luna, task prompts, evidence and the cohort fixed; change the harness. | Three native profiles per task. Reuse the exact matched full control within each task, not the earlier relay cohort. |
| [Q3: Model comparison](Q3-model-comparison/) | Keep Simple, task prompts, full evidence and the cohort fixed; change the model. | Three profiles per task; Luna controls and Sol/Astra require exact native model receipts. |
| [Q4: Repeatability](Q4-repeatability/) | Run the same frozen model, Harness and task three independent times; measure agreement and economic variation. | Six Luna combinations, three repetitions each: 9 ZeroShot/N200 and 9 Modeling/N500 groups; see separate repeatability manifest. |

Historical reviewed `results.json` files remain their original non-Harbor V9
evidence. Q2 has a separate reviewed [native-results.json](Q2-harness-comparison/native-results.json).
The previous reviewed Modeling N200 reports and JSON are historical evidence;
they cannot qualify any N500 arm, control or matched aggregate. Replace a
current displayed arm only after its own complete verified N500 run, and
publish new matched comparisons separately when all required N500 arms
qualify. No numerical result from one execution protocol is silently
relabelled as another. Query-specific logs, usage, decision ledgers and raw comparison
receipts stay in ignored local storage. Current entry options:
`--task copy_trading_zeroshot|copy_trading_modeling --shared PATH --examples PATH --dry-run`
(optional `--jobs-dir PATH`). ZeroShot remains the default. Add
`--qualify-server-roster` to `--dry-run` to start only the actual MCP
and verify its server-owned admission receipt, without an Agent/model run.
The numbered shared-data V1 and both task-data releases are private; a fork alone grants no access to them.
See [native resources and evidence rules](../tasks/_harbor/README.md).

Each mode has 9 unique arms for Q1–Q3: five Q1 arms, two additional Q2
Harness arms and two additional Q3 model arms. The same exact Simple + Luna
full control can be reused across these three questions within a mode:
18 unique arms / 6,300 scored decisions across both modes (9 × 200 + 9 × 500).
Q4 remains
separate independent repetitions. The current Q3 design is Luna/Sol/Astra;
additional core model profiles are not silently added to an old comparison.

The official [task-data V2](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/2)
is pinned to the independently verified [artifact receipt](../docs/kaggle-task-metadata-v2/verification.json):
3,024,516,894 bytes, SHA-256
`4f367588460616b7f276da68ecbbdaa1fe8e46c8b282a2bd050093b1d97d7699`.
The V2 builder adds per-example, attested original launch metadata without
altering any of the original values or rows. The fixed N500 Modeling roster
retains ordered identity SHA-256
`838d3bfd6e380f1379152c2a9aa3c8d6a2a74a581809311f6f5fc67f5a5876a5`,
cutoff `2024-10-17T14:43:57.963000+00:00`, and rendered v6 instruction
SHA-256 `267b6ba7667fe6e4fbcba33d0fca3e0c63c7afd3033683e027bacdfc1672f4f8`.
It has 500/500 verified initial names, symbols and URIs. Its deterministic
all-follow reference is $1,054.7161855 invested, +$67.3328559 net realized
P&L, 6.3839786% ROI. The analyzer recomputes this from the matched official rows.
The MCP server receives seed/N, selects and commits the private roster
itself, and issues the next chronological signal through the task MCP; the
host preserves the server-generated commitment and no local task database is
handed to the Agent. Each roster document binds its source commit, so its
file SHA is recorded per run rather than shared between source revisions.
The actual two-lane server-only qualification passed at
[`eb9d40b`](https://github.com/realTaki/memebench/commit/eb9d40ba230a145dbc68583b16a49c53f34d23f5).
The Model N500 V2 startup admission SHA-256 was
`e78fecd10252509c67e5adc44235799a60c2f80a61cb6ad39b1f5b67a5d00940`;
the separate ZeroShot N200 V1 admission SHA-256 was
`c43ae2625e1627a02b1ae5f617e09fe7a315ce88c6e09177c1eec8639734ee9e`.
Each arm must use the registered release; the common native launcher enforces
the expected version. No-model qualification is not an experimental result.

Use `native_score.py --task copy_trading_modeling --question Q1|Q2|Q3 --job
ARM=PATH ...` to replay completed Modeling arms and paired contrasts, or
`--task copy_trading_zeroshot` for that cohort. The trusted native receipt,
model identity, exact history and evidence treatment, ordered row binding,
canonical score, and all-follow reference are checked separately for each
mode. Modeling incomplete/late runs do not receive an imputed score.
The legacy full-matrix `--question modeling --modeling-job HARNESS=PATH`
report is standalone only. Do not combine it with a ZeroShot experiment
under a single `--examples` path: the task dataset releases differ.
