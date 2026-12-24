# Copy Trading ZeroShot benchmark runs

Each directory is a model and harness. The [ranking and reproduction guide](../README.md) index the published runs and their original results. [Rules and verifier](../../tasks/copy_trading_zeroshot/) belong to the task.

Native Harbor entries: [Codex + GPT-6.3 Astra](codex+GPT-6.3-Astra-Medium/run.sh) and [Antigravity CLI + Gemini 4 Neon](antigravity-cli+Gemini-4-Neon-Medium/run.sh). The native taskset uses `--seed 42 --size 200 --paper-sample` by default (`--no-paper-sample` selects all eligible cases), one fresh isolated five-minute trial per requested case. For actual model runs, releases can be checked with `--dry-run` without model requests. Read the [taskset and provider-only admission notes](../../tasks/_harbor/README.md#zeroshot-native-batch) before a real run.

[Local native Harbor comparison: Luna Medium, three harnesses, seed 42/200](native-local-luna-medium-seed42-200.md) reports 600/600 submitted answers after one explicitly authorized Codex #108 repeat, with original failed-attempt costs preserved, separately from the historical leaderboard.
