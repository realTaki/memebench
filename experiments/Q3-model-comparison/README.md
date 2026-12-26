# Q3: Does model choice change the follow rate?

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

The [completed Astra full-evidence ZeroShot arm](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-astra-simple-seed42-200.md) is the same native benchmark job `copy_trading_zeroshot-f930d1b754c5` (batch SHA-256 `1f2c4439bfe10998b4e09fb0857de41a8eafd4a0bf6115b7203233154e59f0b2`, 64 original accepted decisions plus 136 resumed). Reuse that exact result as `--job astra`; do not duplicate inference. It returned 87/200 follows, +$24.91 realized P&L, 12.12% ROI. The [completed Sol full-evidence ZeroShot arm](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-sol-simple-seed42-200.md) is job `copy_trading_zeroshot-4e0a9c78c87d` (batch SHA-256 `c738812859b77e38f0f0a344444cca85edfbf6926ec80bd4a00f9e5a7304c9c9`, 121 original accepted decisions plus 79 resumed with the same participant/evaluator images). Reuse as `--job sol`. It returned 99/200 follows, +$21.54 P&L and 9.38% ROI. The matched current ZeroShot Luna full arm is not yet verified complete; no three-model aggregate is reported.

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

The [verified Astra N500 full-evidence arm](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-astra-simple-seed42-500.md) completed all 500 accepted decisions (job `copy_trading_modeling-8abd9696af5a`, batch SHA-256 `bfd0b2339656bda39d2dcf2f2c52136e58ce65e301c02bfda0cf8c77b7c06814`): 374 follows, +$75.77 P&L on $745.14 capital. The [V2-admitted all-follow reference](../../benchmarks/copy_trading_modeling/all-follow-paper-seed42-500-v2.md) is +$67.33. Luna and Sol N500 remain pending; no current paired contrast is asserted.

```sh
for arm in luna sol astra; do
  "./$arm/run.sh" --task copy_trading_modeling --shared /path/to/shared-v1 --examples /path/to/examples-v2 --dry-run
done
python ../native_score.py --task copy_trading_modeling --question Q3 \
  --shared /path/to/shared-v1 --examples /path/to/examples-v2 \
  --job full=/private/luna --job sol=/private/sol --job astra=/private/astra
```

### Historical matched Modeling v6 / N200 comparison (not current N500)

The [completed historical Astra N200 full-evidence arm](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-astra-simple-seed42-200.md) is the native benchmark job `copy_trading_modeling-a516f48d5a21` (batch SHA-256 `cf177f887a18963bdc026b57637b2491641ffba2a72f33fba9e89093439a0112`).

The [completed historical Sol N200 full-evidence arm](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-sol-simple-seed42-200.md) is job `copy_trading_modeling-f304682355b6` (batch SHA-256 `b53753c5aa0ec3e83feb2cf2f4b673eadeb0fcd39023bebc761d5c5c8a28ada7`). The [historical Luna N200 control](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-simple-seed42-200.md) is job `copy_trading_modeling-0163d0af9a1b`, the verified original unprojected v6 full condition. These three sealed results and their prior aggregate remain historical, not inputs to the current N500 analyzer. All three matching N500 jobs must complete before a new Q3 aggregate is reported.

| Model · Medium | Followed | Capital | Realized P&L | ROI |
| --- | ---: | ---: | ---: | ---: |
| Luna | 0/200 (0%) | $0.00 | $0.00 | N/A |
| Sol | 153/200 (76.5%) | $256.06 | +$48.38 | 18.89% |
| Astra | 143/200 (71.5%) | $218.41 | +$55.56 | 25.44% |

The [matched aggregate and paired intervals](native-modeling-v6-matched-results.json) were calculated offline from all 600 accepted decisions: same 200 ordered Modeling signals, cutoff, v6 instruction, full supplied evidence, native Simple harness, progressive history and scoring. The all-follow reference is +$53.49. Sol minus Luna is +$48.38 (paired mint-cluster 95% interval +$9.40 to +$97.47), Astra minus Luna +$55.56 (+$9.00 to +$113.66). Astra minus Sol is +$7.18 (−$13.69 to +$41.62), following five percentage points less: 30 Sol-follow→Astra-skip and 20 Sol-skip→Astra-follow. Omitting the two largest absolute P&L contributions changes Astra-minus-Sol to −$6.11; this is post-hoc sensitivity only and does not change scores.

Intervals describe case-mix uncertainty, not repeat-run variability. The immutable execution source commits, actual provider recovery, and overlapping execution vary; Luna's original non-projected full condition and the later explicit full projection are verified, not pooled with historical fixed-cutoff or ZeroShot runs. These are observed configurations, not an isolated causal model effect. Additional benchmark models remain outside Q3 unless explicitly registered. Historical V9 results below remain separate.

### Separate exploratory chronology diagnostic (outside Q3)

The [Terra Pi Modeling report](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-terra-pi-seed42-200.md#retrospective-chronology-sensitivity-not-a-ranking-result) illustrates why same-count global selection can be confounded by chronology. On its original sealed 200-case run, all 12 skips were early and the last 153 were all followed; the observed P&L advantage over global 188-of-200 uniform selection was +$1.9192, but a fixed quartile same-count expectation changed that to −$0.2194 with $1.4087 more capital. This is a separate retrospective example using Terra/Pi, **not** a registered Q3 Simple-model arm or a change to any official score.

## Historical matched V9 results (not Harbor)

The original three-model comparison covers the same 200 paper cases in each
arm. It reuses verified Simple leaderboard submissions; there were no model
calls for this analysis. Terra was added later and is outside this comparison.

| Model · Medium | Followed | Capital | Replay P&L | ROI |
| --- | ---: | ---: | ---: | ---: |
| Luna | 18/200 (9%) | $53.10 | $+2.16 | 4.06% |
| Sol | 27/200 (13.5%) | $62.65 | $+0.63 | 1.00% |
| Astra | 42/200 (21%) | $95.32 | $+20.92 | 21.95% |

Follow rate rose across Luna, Sol and Astra on this cohort. Astra followed
12 percentage points more often than Luna (95% mint-cluster interval
+5.58 to +18.45 pp); Sol minus Luna was +4.5 pp (−0.51 to +9.74 pp).
This is a result for these model configurations, not a general relationship
between capability and trading behavior.

The three pairwise P&L intervals include zero. Astra's observed +$18.77
advantage over Luna is concentrated: excluding the two largest positive
per-case contributions in a post hoc sensitivity makes the contrast −$0.47.
This sensitivity does not change official scores.

[Results and paired intervals](results.json) use 10,000 shared bootstrap draws
over 183 token mints, seed 42. The unadjusted intervals measure case-mix
uncertainty, not repeated model-run variability. Execution windows differed.
The published selections use 1 Luna, 18 Sol and 4 Astra same-protocol repairs;
all 600 selected decisions answered. This analysis is not an uncorrected
reliability comparison. The JSON links each result and its source provenance.
