# Copy Trading Modeling benchmark runs

The [task](../../tasks/copy_trading_modeling/README.md) fits once, then evaluates 200 chronological signals in one shared live window. Each directory here belongs to one model and harness:

| Harness | Model | Entry |
| --- | --- | --- |
| Codex CLI | GPT-6.3 Astra, medium | [run](codex+GPT-6.3-Astra-Medium/run.sh) |
| Antigravity CLI | Gemini 4 Neon, medium | [run](antigravity-cli+Gemini-4-Neon-Medium/run.sh) |
| Scripted oracle | No model; synthetic infrastructure qualification | [run](oracle+scripted/run.sh) · [receipt](oracle+scripted/qualification.json) |

There are no comparable V2 model scores yet. For dataset, roster and runtime setup see the [shared Harbor infrastructure](../../tasks/_harbor/README.md).
