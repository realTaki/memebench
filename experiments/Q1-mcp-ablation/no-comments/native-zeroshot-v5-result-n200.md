# Q1 · ZeroShot 200: hide reply data

**Result:** 200/200 explicit accepted decisions per condition. No comments followed 91 (45.5%); full evidence followed 81 (40.5%). Realized P&L was **+$19.42** versus −$4.96, paired difference +$24.38. One run per condition; not a causal or repeatability claim.

| Metric | Full evidence | No comments | Difference |
|---|---:|---:|---:|
| Scored cases | 200 | 200 | 0 |
| Followed | 81 (40.5%) | 91 (45.5%) | +10 (+5.0 pp) |
| Gross capital | $171.910695 | $208.564914 | +$36.654219 |
| Realized P&L | −$4.958250 | +$19.421436 | +$24.379686 |
| ROI | −2.8842% | +9.3119% | +12.1961 pp |
| Successful structured market/history read coverage | 200/200 (100%) | 200/200 (100%) | 0 pp |

Independent official V1 replay matches the [same-cohort full control](../../../benchmarks/copy_trading_zeroshot/native-direct-pnl-v5-luna-simple-seed42-200.md), seed 42, frozen prompt and projection source, across all 200 selected cases. The [same-roster all-follow reference](../../../benchmarks/copy_trading_zeroshot/all-follow-paper-seed42-200.md) realized +$29.171245 on $402.458056 capital, exceeding the restricted arm by $9.749809. This is a Q1 ablation and does not enter full-evidence ranking or mainline sensitivity.

## Paired decisions and sensitivity

There were 42 changed decisions (16 follow→skip, 26 skip→follow), 65 common follows and 93 common skips. Joint mint-cluster resampling (183 mints, 10,000 draws, seed 42) gives descriptive unadjusted 95% case-mix intervals for no-comments minus full:

- Follow rate +5.0 pp [−1.44, +11.39].
- Realized P&L +$24.38 [+$1.09, +$57.27].
- ROI +12.20 pp [+0.37, +30.77].

Omitting the largest absolute contribution only as a post-hoc diagnostic gives +$11.73; omitting the two largest gives +$5.14. The primary result retains all 200. The P&L interval excludes zero for this case-mix resampling, not for independent reruns. Different source history, actual peer exposure and one stochastic run per condition do not identify a causal removal effect; no multiple-testing adjustment or repeat-run uncertainty is estimated here.

## Actual comment-specific delivery

The mask removes supplied reply records and comment-bot statistics while retaining native tool schemas, other metadata and raw transactions. It uses a fixed unavailable receipt, never a fabricated zero. Unlike the persistent Modeling ablation, the ZeroShot full control actually had directly delivered comment-specific evidence in most cases.

| Observed accepted cases | Full | No comments |
|---|---:|---:|
| Any comment-specific tool return | 197/200 | 193/200 |
| Positive visible reply count or nonempty reply file descriptor | 149/200 | 0/200 |
| Parent role received a comment-specific return | 197/200 | 193/200 fixed unavailable |
| At least one specialist received a comment-specific return | 10/200 | 15/200 fixed unavailable |
| Nonempty reply-file descriptor | 32/200 | 0/200 |
| Later local command explicitly referenced a reply file, exit zero | 3/200 | 0/200 |

The full arm had 205 comment-bot returns (154 positive visible-reply counts, 51 zero), 40 reply returns (34 nonempty file descriptors, six empty), and the first observed positive result at elapsed case ordinal 2. Every one of the masked arm's 229 comment-specific returns was the exact fixed unavailable message (207 comment-bot, 22 replies; first at ordinal 1). No positive values, row count or reply file was delivered in those returns. Verified role evidence distinguishes parent and specialist returns; a later role action or delegation return does not show that a specialist passed particular comment content to the parent. A nonempty descriptor offers a readable file, but the trace records an explicit local command reference with exit zero in only three full-control cases. Even those references are evidence of access, **not proof the model read or relied on every reply**.

Both arms obtained successful structured market/history data on 200/200 accepted independent cases (full: 200 market, 94 history; mask: 200 market, 90 history). The mask had 3,102 matched tool call/result pairs versus 3,149 full; all 200 submitted booleans match the trusted evaluator. Comment delivery is demonstrably different; consumption, the role of this data in individual decisions, and causal explanation remain unestablished.

## Execution, timing and cost

Fresh native Simple Agent per case, direct subscription OAuth, exact returned `gpt-6-luna` Medium, 300-second Agent limit. Natural complete, all 200 answered; no timeout, no-answer, invalid infrastructure attempt, native incomplete or missing terminal, observed 429 or compaction.

| Measurement | Actual |
| --- | ---: |
| Agent phase total | 4,977.159659 s |
| Mean Agent time/task | 24.885798 s |
| Median Agent time/task | 19.498936 s |
| Exact Luna HTTP 200 / terminal responses | 832 / 832 |
| Reported input / cached input / output | 5,829,729 / 4,218,445 / 90,322 |
| Input-weighted cache hit | 72.360911% |
| Max individually metered input | 13,443 |
| Reference API-equivalent total | $0.24847385 |
| Reference API-equivalent per task | 0.124237¢ |

Agent execution durations exclude setup and verifier. Every metered input stayed below the 272,000-token long-context threshold. Pinned Luna reference rates USD/million uncached $0.10, cached $0.01, output $0.50; not actual subscription billing.

## Reproducibility

- Job `copy_trading_zeroshot-4278014775be`, [actual pinned source 32b956b](https://github.com/realTaki/memebench/tree/32b956b45daa5b17888197d99aeb0f5adf675439); full control `copy_trading_zeroshot-1fcb0861fbd8`, source `714d1dd13171b8838b6dcd9f224b034b55412979`, batch `6c06b36729ffb40cf1e1d900f961dd2d5003be483754093fcaea58ae60a15b62`. The exact final V1 replay, canonical native analyzer, matched paired comparison and all 400 selected actual session traces were verified.
- Batch SHA-256 `578d0fcbea68ad5ff2809121a65ab003417e6035130807cc304116bf28cf88a1`; ledger `22c117605d715e065f36035c5e65ad06bfe9694e1bcdc93e0945749363227d3c`; plan `9b5e755a4df119dc66b6c519c25a338c7453ab304c646be7ec14e1ef520947d2`; aggregate `8ed3b246ffceeae0754ae475d8ba1469f4742c8598c67239a3103a87819df972`; roster `1b0b9fe1ec09ddbeadc5e75ccdad1eab3fa907c3e5ff506d92f3740af255ca15`; admission `c25c0aeb7ec9b48ad9d7652b2986f37c2fdc8fc061ed04937051a2a36152857e`.
- [Machine-readable aggregate](native-zeroshot-v5-result-n200.json) and [canonical analyzer](https://github.com/realTaki/memebench/blob/2a1f7e2dbcb6d1acd87c17a9af54f06fe1287245/experiments/native_score.py). No raw decisions, comments, private identity addresses, or session text released.
