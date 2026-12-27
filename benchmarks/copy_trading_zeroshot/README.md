# Copy Trading ZeroShot benchmark runs

Each directory is a model and harness. The [ranking and reproduction guide](../README.md) index the published runs and their original results. [Rules and verifier](../../tasks/copy_trading_zeroshot/) belong to the task.

The 12 [current native model/Harness entries](../README.md#run-a-configuration) cover GPT Luna, Terra, Sol and Astra Medium with Simple, Pi and Codex SDK. The native taskset uses `--seed 42 --size 200 --paper-sample` by default (`--no-paper-sample` selects all eligible cases), one fresh isolated five-minute trial per requested case. For actual model runs, releases can be checked with `--dry-run` without model requests. Read the [taskset and provider-only admission notes](../../tasks/_harbor/README.md#zeroshot-native-batch) before a real run.

The [current leaderboard](https://realtaki.github.io/memebench/#current-ranking) contains all twelve verified native groups, with the [same-roster all-follow reference](all-follow-paper-seed42-200.md) and common-tail sensitivity kept separate from the official scores.
