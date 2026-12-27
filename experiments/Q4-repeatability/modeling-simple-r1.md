# Q4 · Modeling 500 · Simple Agent + Luna Medium · R1

**Verified individual repetition 1 of 3.** All 500 chronological live signals submitted accepted Boolean decisions, 156 follows (31.2%), $280.496523 gross capital, **+$49.268874** realized P&L and 17.564879% ROI. This is not a three-run repeatability estimate or a new mainline leaderboard point.

| Metric | Modeling R1 | Same-roster all-follow |
|---|---:|---:|
| Scored | 500 | 500 |
| Followed | 156 (31.2%) | 500 (100%) |
| Gross capital | $280.496523 | $1,054.716186 |
| P&L | +$49.268874 | +$67.332856 |
| ROI | 17.564879% | 6.383979% |

R1 realized $18.063982 less absolute profit than all-follow on lower capital. Independent native analyzer, Q4 frozen-identity check and official V2 Parquet replay all passed exactly 500/500, including all 500 progressive history boundaries. No trial was salvaged from an earlier core or ablation experiment.

## Observed execution

Fresh continuous native Simple + GPT-6 Luna Medium, full evidence, seed 42, paper sample, one fresh fit and progressive as-of history with keyset pagination. Fit sealed voluntarily in 14.240895 s; actual live phase 5,556.575876 s (11.113152 s/live task), for 5,570.816772 s combined. The measured native Agent phase was 5,572.102999 s including phase transition overhead. Both phases remained within their frozen 1,800/15,000 s caps.

| Measurement | Actual |
|---|---:|
| Native HTTP200 / exact returned Luna completed terminals | 1,578 / 1,578 |
| Reported input / cached / output | 201,140,725 / 200,145,384 / 94,100 |
| Cache token hit rate | 99.505152% |
| Max individually metered input | 253,541 |
| Compactions completed / failed | 2 / 0 |
| Reference API-equivalent reported cost | $2.14803794 |

All measured inputs are below 272,000 tokens. No observed HTTP429, incomplete or missing terminal. Both compaction summaries are included in the meter (492,436 input/427 output, 15.697 s summary time), not double counted. The reference cost uses the pinned standard rates $0.10/$0.01/$0.50 per million uncached input/cached input/output tokens, not actual subscription billing.

Actual visible tool calls: 503 history queries, 501 market summaries, 61 local-shell calls, 501 signal claims, 502 submit calls (call counts can exceed the verified 500 accepted decisions), one history catalog, six session status and one fit seal. Tool invocation does not prove consumption or hidden reasoning.

The longest genuine skip streak was 151 consecutive accepted false decisions (#332–482). On #1–331, 152 follows earned +$49.114200; on #332–482, no trades earned $0 (undefined ROI, same-segment all-follow −$11.875728); on #483–500 four follows earned +$0.154674. The streak began before the second compaction and persisted beyond it. This temporal pattern is descriptive; there is no evidence that compaction caused the skips. No special strategy constraints, score replacement or rerun were applied.

## Reproducibility

- Actual immutable execution and MCP source [29be508](https://github.com/realTaki/memebench/tree/29be50812d37d96e2d0247d607384994f8ef07ee), source signature `84985577c37e216e01a13f09691be9e10d726074fc6d2f9e402747b7d1c7220a`; [profile](../../benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/config.json), profile SHA256 `89c70ce7d58de7eb69e71d447cde9deedc04bdeedad0c9c41966a65890929da8`.
- Job `copy_trading_modeling-e2fb55f804f5`, finished 2026-12-27 09:11:44.831264 UTC. Batch `c3e1690039863fb2d552179f65802a96eb79be222ff5fb3b380197c2e36533cf`, plan `77f5486bd886fc851148bf00f173578f349e58ccb77ae9b26bea9b2aa1530278`, ledger `14805d799141929cca39cecfce393385bc9a1942d4e6ad89bd4cbf9b81bdd6b4`, evaluator `9bbe12d65cb15a40e257829375e9992e898581d9b590a8a819810b7b7ebb4e23`, ordered identity `838d3bfd6e380f1379152c2a9aa3c8d6a2a74a581809311f6f5fc67f5a5876a5`, server admission `6792193126ef1c3eb79559b13cd154ffd535dc6d417f2e8cc76f548d708465ad`.
- Shared dataset V1, official task V2 Parquet SHA256 `4f367588460616b7f276da68ecbbdaa1fe8e46c8b282a2bd050093b1d97d7699`, cutoff 2024-10-17 14:43:57.963 UTC; full projection, v6 rendered prompt `267b6ba7667fe6e4fbcba33d0fca3e0c63c7afd3033683e027bacdfc1672f4f8`.
- [Machine-readable aggregate](modeling-simple-r1.json), ten exact artifact hashes and observed native meter verified. The prescribed paired ZeroShot R1 peer was still active when Modeling completed; actual overlap is pending both terminal receipts. No overlap duration or repeat agreement is fabricated. R2/R3 pending.

Only reviewed aggregate metrics, source and artifact digests are published; private case ledger and session content stay outside Git.
