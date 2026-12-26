# Q1 · ZeroShot 200: hide name and symbol

**Result:** 200/200 explicit accepted decisions in each condition. No name/symbol followed 89 (44.5%); full evidence followed 81 (40.5%). Realized P&L improved by **+$9.33** from −$4.96 to +$4.38. This is one run per condition; the matched case-mix interval includes zero.

| Metric | Full evidence | No name/symbol | Difference |
|---|---:|---:|---:|
| Scored cases | 200 | 200 | 0 |
| Followed | 81 (40.5%) | 89 (44.5%) | +8 (+4.0 pp) |
| Gross capital | $171.910695 | $195.258268 | +$23.347573 |
| Realized P&L | −$4.958250 | +$4.376625 | +$9.334875 |
| ROI | −2.8842% | +2.2415% | +5.1257 pp |
| Successful structured market/history read coverage | 200/200 (100%) | 200/200 (100%) | 0 pp |

Matched [full native control](../../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-luna-simple-seed42-200.md), same ordered official V1 200-case cohort, seed 42, frozen prompt, full/identity-mask projection source and initial signal proof. The same-roster [all-follow reference](../../../benchmarks/copy_trading_zeroshot/all-follow-paper-seed42-200.md) realized +$29.171245 (7.2483% ROI, $402.458056 capital); the restricted arm was $24.794620 below it. This is an ablation result, not another full-evidence leaderboard entry.

## Paired decisions and sensitivity

The mask changed 38 of 200 decisions: 15 follow→skip and 23 skip→follow. Both followed 66 cases and both skipped 96. Resampling 183 mints jointly with replacement (10,000 draws, seed 42) gives unadjusted descriptive 95% case-mix intervals for the mask minus full:

- Follow rate: +4.0 pp [−2.01, +9.90].
- Realized P&L: +$9.33 [−$17.03, +$42.86].
- ROI: +5.13 pp [−8.19, +24.44].

The primary contrast retains all 200. Omitting the single largest absolute contribution only as a descriptive sensitivity reverses the P&L difference to −$3.32; omitting the two largest gives +$3.07. This is not evidence of a scoring error. Both conditions used the native Simple Agent and Luna Medium; distinct source/recovery history, shared MCP peer exposure and one stochastic run per arm prevent isolating a causal mask effect. These intervals describe case mix rather than repeat-run uncertainty.

## Actual intervention and evidence use

The evaluator removed only issued token name and symbol, not available transaction/price/identity-address facts, optional other metadata, the native tool list or independent computation. The selected session traces matched 2,954 tool call/result pairs and all 200 explicit submissions; 205 actual token-metadata rows were independently checked as null name/symbol. The trace review also verified 249 masked role observations. No raw identifiers or decision rows are exposed here.

Using the same evidence-use definition as the full control, all 200 independent cases obtained a successful structured market summary, and 79 also obtained wallet/token history (full: 200 market, 94 history). The unique union is 200/200 in both conditions. There were 232 market calls, 86 wallet-history, 51 token-history and 54 local-shell calls in the restricted arm. The effect on follow rate/P&L is not a change in this already saturated read-coverage metric; tool choices, reasoning and outcomes are distinct observations.

## Execution and reference cost

Fresh native Simple Agent per case, exact returned `gpt-6-luna` Medium via subscription OAuth; 300 seconds per case. The 200 score-bearing trials produced 716/716 exact Luna HTTP200 terminals, 5,077,852 reported input / 3,599,493 cached / 76,825 output, 70.8861% input-weighted cache hit, max metered input 12,947. Zero answered-case timeout, no incomplete or missing terminal and no observed compaction. Selected Agent phase total 4,428.525002 s, mean 22.142625 s/task, median 16.531988 s/task (setup/verifier excluded). The reference API-equivalent selected cost is $0.22224333 / 0.111122¢ per task, not actual subscription billing.

Original job `542fbfc92828` produced 65 accepted answers. A reviewed infrastructure read failure invalidated the first attempt at #66 before scoring; its two completed native turns (13,347 input, 8,204 cached, 270 output; measured cost $0.00073134) are separate and not included in the accepted score or selected time. Original #67 had been canceled before Agent execution, with no fabricated usage or duration. The reviewed host-only correction preserved the actual participant image and all 65 decisions, and the resumed job `c644c84ca492` supplied the remaining 135 accepted answers, no duplicate or invented decisions. Known total reported reference cost $0.22297467 across those attempts; 201 of 202 attempt durations observed. Original stopped-run evidence is retained, not overwritten.

## Provenance

- Actual original source [9635dec](https://github.com/realTaki/memebench/tree/9635decb092eaa1d634849398a2579f66ce1b688), reviewed host-only successor [7e16cc8](https://github.com/realTaki/memebench/tree/7e16cc8b1aa0f19e62414706dc8987e84128f454), same participant image prefix `f6b2acef`. Independent canonical analyzer and full V1 replay passed for all 200 accepted decisions and exact paired comparison with the current full control.
- Final batch SHA-256 `58d2a8015ec8ebc2593d9fde9a0785bf052c5be83a78e893e6fde89a6f7225fd`; ledger `d162437f0fc9e8031051fb533e27d65ae5197700b3cc1d592bca7e0defdf6eec`; plan `17c41c81e293de5127a001800540b27ace0706d41196b0a2be196f721956f768`; aggregate `a1506513953022f18799feff5a027d946bb2d029f240a5f3f2e0e1b359e3d860`; roster `7f67dffc18500e5c31868f9b86a1fe18b3e815d264491f312d6ece7412b33192`; admission `e782c7a3c5d259956ae83341c2327a4a11cf0f515a224e50b60d6d1cd1826b24`; resources `2964448efe992e6c9da50290044760cb8cdba324274589316049406df336a79c`.
- [Machine-readable aggregate and exact lineage](native-zeroshot-v5-result-n200.json), [analyzer](https://github.com/realTaki/memebench/blob/32b956b45daa5b17888197d99aeb0f5adf675439/experiments/native_score.py). Historical and Modeling results are separate. Three other current ZeroShot masks remain pending.
