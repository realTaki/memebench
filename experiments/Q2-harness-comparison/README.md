# Q2: How does harness choice change copy-trading decisions?

## Reproduce the native entry

The current direct-native P&L rerun uses the frozen `paper-aligned-copy-pnl-v5-zeroshot-initial-metadata` task instruction (SHA-256 `0e1c13073630b40771a4c1a2c69f49a6a7363e99f1a26b85c1f1a75b3e01969b`) for all three Harnesses.

```sh
cd experiments/Q2-harness-comparison
./simple-agent/run.sh --shared /path/to/shared-v1 --examples /path/to/examples-v1 --dry-run
# After authorization for fresh model work, omit --dry-run.
# The Pi and Codex SDK directories use exactly the same Harbor runner and roster contract.
```

The question fixes seed 42, 200 paper-cohort examples and 300 seconds; the
native runner owns timing, resource ceilings and complete job receipts.
It does not accept legacy queue slices or inline adapter overrides.
The current ZeroShot experiment has three verified matching full controls:
[Simple](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-luna-simple-seed42-200.md),
[Pi](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-pi-seed42-200.md) and
[Codex](../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-luna-codex-seed42-200.md).
Replay the current matched cohort with the common analyzer, without model calls:

```sh
python ../native_score.py --task copy_trading_zeroshot --question Q2 \
  --shared /path/to/shared-v1 --examples /path/to/examples-v1 \
  --job full=/private/simple --job pi=/private/pi --job codex=/private/codex
```

## Current Modeling v6 / N500 comparison

Run the same three Harness arms with `--task copy_trading_modeling`, the
fixed Luna Medium model, full native evidence and the common v6 task
instruction. The separate seed-42 roster contains 500 chronological paper
signals, with 1,800 s fitting and a single 15,000 s live deadline for the
persistent Agent. Compare identical task mode, scope, roster, evidence and
model; fit/live time and native Harness differences remain observed outcomes.
Reuse the three **completed matching N500** mainline Luna jobs as Q2 arms
without repeating inference solely for the experiment; the same N500
Simple + Luna full-evidence job also serves Q1 and Q3. See the
[current exact cohort, prompt and evidence gate](../README.md). All three N500 arms are complete. See [Simple](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-simple-seed42-500.md), [Pi](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-pi-seed42-500.md), and [Codex with matched comparison](../../benchmarks/copy_trading_modeling/native-direct-pnl-v6-dynamic-luna-codex-seed42-500.md).

```sh
for arm in simple-agent pi-agent-session codex-sdk; do
  "./$arm/run.sh" --task copy_trading_modeling --shared /path/to/shared-v1 --examples /path/to/examples-v2 --dry-run
done
python ../native_score.py --task copy_trading_modeling --question Q2 \
  --shared /path/to/shared-v1 --examples /path/to/examples-v2 \
  --job full=/private/simple --job pi=/private/pi --job codex=/private/codex
```

Use `--task copy_trading_zeroshot` with the same analyzer for current direct
v5 Q2. It reports canonical P&L,
paired flips, mint-cluster intervals and all-follow reference separately.
