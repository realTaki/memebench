# Q1 · ZeroShot 200: hide basic metadata

**Result:** all 200 cases answered in both arms. No basic metadata followed 87 (43.5%) and realized **+$17.38** on $164.34 gross capital (10.58% ROI). Full evidence followed 81 (40.5%) and realized −$4.96. All five current Q1 ZeroShot and all five Modeling conditions are now verified. This restricted-evidence arm is not a full-evidence leaderboard point.

| Metric | Full evidence | No basic metadata | Difference |
| --- | ---: | ---: | ---: |
| Scored / answered | 200 / 200 | 200 / 200 | 0 |
| Followed | 81 (40.5%) | 87 (43.5%) | +6 (+3 pp) |
| Gross capital | $171.910695 | $164.341605 | −$7.569090 |
| P&L | −$4.958250 | +$17.381671 | +$22.339921 |
| ROI | −2.8842% | +10.5765% | +13.4608 pp |
| Structured market/history read coverage | 200/200 | 200/200 | 0 pp |

Independent V1 replay matched every selected decision and the [current full control](../../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-luna-simple-seed42-200.md); seed 42, identical ordered cohort, frozen prompt and projection source. The [all-follow reference](../../../benchmarks/copy_trading_zeroshot/all-follow-paper-seed42-200.md) realized +$29.171245 on the same cohort, exceeding the restricted arm by $11.789574.

## Paired comparison

50 decisions changed: 22 full follows became skips, 28 full skips became follows. There were 59 common follows and 91 common skips. Mint-cluster resampling (183 mints, 10,000 paired draws, seed 42) gives the unadjusted descriptive 95% case-mix intervals for mask minus full:

- Follow rate +3.0 pp [−3.59, +9.84].
- Realized P&L +$22.34 [−$6.63, +$58.49].
- ROI +13.46 pp [−3.96, +37.74].

Removing the two largest absolute flip contributions as post-hoc sensitivity leaves +$3.10 P&L; the primary score retains all 200. These intervals do not measure repeat-run uncertainty and cross zero. One run per arm, distinct execution/peer exposure and a reviewed host-only recovery prevent causal attribution.

## Verified treatment and observed tool use

All 200 actual initial parent observations equal the registered projection of their full-control observations. Launch time/block/transaction, creator, pool and URI present in all 200 full observations were absent in all 200 masked observations. Name and symbol, permitted financial data, historical transactions and local computation remained available; this is direct-field withholding, not a guarantee that incidental clues are impossible.

| Affected structured tool pages | Full | No basic metadata |
| --- | ---: | ---: |
| Entry context | 262 | 267 |
| Early-buy signals | 227 | 231 |
| Gradual-bundle evidence | 218 | 223 |
| Token launches | 166 | 203 |
| Market summary | 247 | 249 |
| Token metadata | 164 | 183 |
| Total | **1,284** | **1,356** |
| Direct registered lifecycle fields observed | **1,282** | **0** |

Affected pages were delivered across all 200 cases in each arm. The successful structured market/history read union is 200/200 in both arms (market 200/200 each, raw token/wallet history 94 full versus 99 masked unique ordinals); 71 local-shell calls in the mask versus 66 full. Actual delivered evidence is not proof of consumption or hidden reasoning. The unchanged native projection also removes direct launch anchors from overview chart metadata while keeping caller-specified fixed windows and chart pixels.

## Native execution and exact recovery

One fresh native Simple Agent per case, direct subscription OAuth, returned model `gpt-6-luna` Medium, ordinary 300-second phase limit. The selected cohort consists of 32 original accepted cases from `66bf1f42238d` plus 168 selected cases from `be00f97a001b`. The original #33 read-only tool transport failure after two completed provider turns was reviewed and invalidated before scoring. The recovery gate independently verified the exact abandoned read-only pages and used the authorized immutable continuation, not a scientific mask change or a duplicated selected answer. Original stopped records remain intact. All 200 selected cases answered, no timeout or no-answer; the native analyzer and exact V1 replay both passed.

| Measurement | Actual |
| --- | ---: |
| Selected Agent phase total | 4,944.454515 s |
| Mean / median Agent phase per task | 24.722273 / 17.461237 s |
| Selected native HTTP200 / terminal responses | 864 / 864 |
| Selected reported input / cached / output | 5,687,296 / 4,139,797 / 94,698 |
| Selected cache hit | 72.790250% |
| Max individually metered selected input | 15,835 |
| Reference API-equivalent selected reported cost | $0.24349687 |
| Reported cost/scored task | 0.121748¢ |

The separately invalidated attempt metered 12,342 input / 7,978 cached / 274 output, $0.00065318. Across the 200 selected, one invalidated and one canceled attempt record there were 866 known completed Luna terminals, total known reference cost $0.24415005; 201 of 202 phase durations observed (4,959.098333 s), one missing rather than fabricated. No observed 429, incomplete terminal or context compaction. Near-terminal shared MCP snapshot reached the configured 8 GiB memory cap with zero OOM/kill; no per-request causal attribution. Reference rates USD/million uncached $0.10, cached $0.01, output $0.50; not actual subscription billing.

## Reproducibility

- Execution sources [34eea7d](https://github.com/realTaki/memebench/tree/34eea7d4eb814614f810d4eb01ea405e330903d0), [3b7e46e](https://github.com/realTaki/memebench/tree/3b7e46e03ece0e7ad26de08d2de474618cda778f); full control `1fcb0861fbd8` source `714d1dd13171b8838b6dcd9f224b034b55412979`.
- Final job `copy_trading_zeroshot-be00f97a001b`, batch SHA256 `1931c3825f2dec3497eceab516af201e5577c507202c03267d5705240134752d`, ledger `0a619425d4c4f3273bd9440d6b3b9edf99ce28e66f5c5c13135b94255b27b6c9`, plan `d7841b64c5a902de4f1c3c3355680405bb0821190769d33d37668d6d5c7107a1`, aggregate `c310b23ce2136734c6682a2ca17e0f204acca9677cd63effdfc5751accf8b045`, roster `339a30423bfa9ba55cc92768cfaadeec9d79393f36b9005515206553a03ffce4`, admission `aa145bdb1eee0cb2665da72e3aa6a326f1f45831350e7a8705cc93fe9c0e3d25`, reviewed transport admission `2d9a18b76127539f6d23085529cf307e4ffa0d8df24777aa4259cb813175d75d`.
- [Machine-readable aggregate](native-zeroshot-v5-result-n200.json); [canonical analyzer](https://github.com/realTaki/memebench/blob/b5573be932cfa72c731f35e79ddc237539fb9693/experiments/native_score.py). All eleven final artifact hashes, selected replay and both sets of actual structured returns independently verified. No raw decisions, private case identifiers, content or logs released.
