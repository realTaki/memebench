# Q3: Does model choice change the follow rate?

The [full-core harness panels](full-core-harness-panels.md) now additionally display all four models (Luna, Terra, Sol and Astra) for Simple, Pi and Codex in both task modes, using 24 existing verified reports with no new inference. The original three-model Simple joint comparison below remains intact; historical source and peer load are distinguished.

Compare GPT-6 Luna, GPT-6.2 Sol and GPT-6.3 Astra, all at Medium. For ZeroShot,
Keep the Simple agent, revised task prompts and the full set of 18 point-in-time
MCP tools fixed. Use the same [pinned](../../tasks/copy_trading_zeroshot/README.md#release-check) paper-only queue, seed 42, 200 cases, a
300-second case budget and the same personal subscription OAuth login.
No web search. Q1 changes the evidence; Q3 leaves it intact.

| Arm | Exact model | Reasoning |
| --- | --- | --- |
| `luna` | `gpt-6-luna` | Medium |
| `sol` | `gpt-6.2-sol` | Medium |
| `astra` | `gpt-6.3-astra` | Medium |

## Direct native Harbor rerun

The exact three-model comparison uses Simple with subscription OAuth, direct
provider transport and the common paper-aligned USD P&L task instruction
(version `paper-aligned-copy-pnl-v5-zeroshot-initial-metadata`, SHA-256 `0e1c13073630b40771a4c1a2c69f49a6a7363e99f1a26b85c1f1a75b3e01969b`). Use only v5 controls; previous prompt versions are separate historical conditions.
Luna, Sol and Astra share the same Simple implementation and native local
evidence interface; the benchmark profile selects the exact requested model.
Use the matched current direct-native-v5 Luna control (also the Q1 full and
Q2 Simple arm). Earlier relay/inline cases and historical V9 are different
protocols and must not be combined with the new results.

Structural route checks are offline: the installed Codex SDK model catalog
contains Luna and Sol Medium; Astra 6.3 uses the existing descriptor
compatibility path with the **exact gpt-6.3-astra request ID**. The native
[Codex subscription model catalog](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/models-manager/models.json)
(CLI 0.180.0, retrieved
2026-12-24T23:10:43Z) declares Sol 6.2's default context window as
500,000 tokens and Astra 6.3's as 272,000 tokens, matching the respective
benchmark profiles. Both declare an optional maximum of 872,000; do not
substitute that maximum or the paid API context window. The [official Codex model guide](https://learn.chatgpt.com/docs/models)
confirms both default values. Simple's explicit
context reserve is 16,384 tokens in both profiles; native OAuth inference
and refresh hosts are chatgpt.com and auth.openai.com. Mocked native
Responses requests confirm exact model IDs and medium effort without a real
provider call. Actual model acceptance is verified separately from returned
provider identity; no substitution or paid API-key fallback.

```sh
cd experiments/Q3-model-comparison
./luna/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
./sol/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
./astra/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
```

Record the pinned cohort, prompt digest, full per-case decisions, submitted
versus failed/timeout/no-answer outcomes, returned model identity and usage
before declaring a comparison complete. Compare realized USD P&L and ROI as
well as follow-rate/paired flips. Keep the official all-case score unchanged;
report leave-one-mint and top-positive-contribution sensitivity separately
to explain whether unusual results are infrastructure faults, valid model
decisions, or research findings. No model inference was started by the route
checks.

The [completed Astra full-evidence ZeroShot arm](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-astra-simple-seed42-200.md) is the same native benchmark job `copy_trading_zeroshot-f930d1b754c5` (batch SHA-256 `1f2c4439bfe10998b4e09fb0857de41a8eafd4a0bf6115b7203233154e59f0b2`, 64 original accepted decisions plus 136 resumed). Reuse that exact result as `--job astra`; do not duplicate inference. It returned 87/200 follows, +$24.91 realized P&L, 12.12% ROI. The [completed Sol full-evidence ZeroShot arm](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-sol-simple-seed42-200.md) is job `copy_trading_zeroshot-4e0a9c78c87d` (batch SHA-256 `c738812859b77e38f0f0a344444cca85edfbf6926ec80bd4a00f9e5a7304c9c9`, 121 original accepted decisions plus 79 resumed with the same participant/evaluator images). Reuse as `--job sol`. It returned 99/200 follows, +$21.54 P&L and 9.38% ROI. The [matched Luna full control](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-luna-simple-seed42-200.md) is complete, including the current matched three-model comparison.

## Current Modeling v6 / N500 comparison

The same three exact models (Luna, Sol, Astra Medium) use the existing native
Simple Agent profiles for `copy_trading_modeling`. Hold its eight tools,
full evidence, v6 instruction, 500 chronological seed-42 paper cases, cutoff,
1,800 s fit and shared 15,000 s live budget fixed. Do not substitute a
ZeroShot full control. Default model context capacities belong to their
respective native profiles; no artificial common truncation or modification
of the model's own context behavior. Structural offline route validation
alone is not evidence of successful inference for Sol or Astra.
Reuse each exact completed N500 mainline Simple arm once, including the
common Luna full control shared with Q1 and Q2. See the
[current exact cohort, prompt and evidence gate](../README.md).

The [verified Astra N500 full-evidence arm](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-astra-simple-seed42-500.md) completed all 500 accepted decisions (job `copy_trading_modeling-8abd9696af5a`, batch SHA-256 `bfd0b2339656bda39d2dcf2f2c52136e58ce65e301c02bfda0cf8c77b7c06814`): 374 follows, +$75.77 P&L on $745.14 capital. The [V2-admitted all-follow reference](../../benchmarks/copy_trading_modeling/all-follow-paper-seed42-500-v2.md) is +$67.33. The [Luna](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md) and [Sol](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-sol-simple-seed42-500.md) full controls are complete; the Luna report includes the matched aggregate.

```sh
for arm in luna sol astra; do
  "./$arm/run.sh" --task copy_trading_modeling --shared /path/to/shared-v1 --examples /path/to/examples-v2 --dry-run
done
python ../native_score.py --task copy_trading_modeling --question Q3 \
  --shared /path/to/shared-v1 --examples /path/to/examples-v2 \
  --job full=/private/luna --job sol=/private/sol --job astra=/private/astra
```
