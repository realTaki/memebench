# Q4 · Modeling 500 · Simple Agent + Luna Medium · R2

**Verified individual repetition 2 of 3.** All 500 chronological live signals received genuine accepted Boolean decisions: 500 skips, no follows, $0 capital and **$0 realized P&L**. ROI is **undefined (no capital)**, not 0%. This is a completed measured result, not missing data, timeout imputation or an unstarted run.

| Metric | Modeling R2 | Same-roster all-follow |
| --- | ---: | ---: |
| Scored / accepted | 500 / 500 | 500 |
| Followed | 0 (0%) | 500 (100%) |
| Gross capital | $0 | $1,054.716186 |
| P&L | $0 | +$67.332856 |
| ROI | N/A | 6.383979% |

Independent native analyzer, Q4 frozen-identity check and complete official V2 Parquet replay passed all 500 cases, including all 500 progressive history boundaries. R2 realized $67.332856 less absolute P&L than the same-roster all-follow baseline. The previously completed [R1](modeling-simple-r1.md) followed 156 and realized +$49.268874; the actual same-roster two completed repeats share 344 skips, with 156 R1 follows becoming R2 skips. This is an interim visual comparison of two observed repetitions, not the final three-repetition variability statistic.

## Observed execution

Fresh native Simple + GPT-6 Luna Medium, full evidence, seed 42, paper sample, new fit and continuous native Agent, progressive as-of keyset history. Fit sealed voluntarily in 13.012407 s; live 2,049.954531 s (4.099909 s/live task), combined 2,062.966938 s. Measured native Agent phase 2,064.259859 s. The fixed 1,800 s fit and 15,000 s live deadlines were not reached.

| Measurement | Actual |
| --- | ---: |
| Native HTTP200 / exact Luna completed terminals | 1,023 / 1,023 |
| Reported input / cached / output | 129,402,990 / 129,154,421 / 19,451 |
| Cache token hit rate | 99.807911% |
| Max individually metered input | 245,503 |
| Compactions completed / failed | 0 / 0 |
| Reference API-equivalent reported cost | $1.32612661 |

No observed HTTP429, missing or incomplete terminal, or context compaction. All individually measured inputs below 272,000 tokens. Reference rates USD/million uncached $0.10, cached $0.01, output $0.50; not actual subscription billing.

Actual visible tool calls: 500 signal claims, 500 submit calls, five history queries, four local-shell calls, one history catalog, seven session status and one fit seal. No market-summary calls. All 500 accepted values were explicit false. The observed all-skip behavior was not a fallback or timeout and was not altered, rerun or replaced. No causal mechanism for strategy choices is established.

## Reproducibility and actual load

- Immutable execution/MCP source [e284ace](https://github.com/realTaki/memebench/tree/e284acee307c03f9dbe74f228c9f45e266e09d71) with the same frozen executable signature `84985577c37e216e01a13f09691be9e10d726074fc6d2f9e402747b7d1c7220a` as R1. [Profile](../../benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/config.json) SHA256 `89c70ce7d58de7eb69e71d447cde9deedc04bdeedad0c9c41966a65890929da8`.
- Job `copy_trading_modeling-a3a0c16c11af`, actual started 2026-12-27 11:36:52.739433 UTC and finished 12:11:32.437606 UTC. Batch `02f81ae650c20e8dfb02a776a5fa4576b6194aaa414b38a95b2ef8f412e1fa90`, plan `e9de4b66af34c0d6a42ac1e8af26bef344e7103f0479015c94548625b9df29a3`, ledger `2b2fee6c3f07fb9d40ffd18379a5f8bd285c15f06c8170dd2a56b992d69f30cc`, evaluator `b36aee56d2da49a8c89841083fc9874eb48faecc28d7d778de41a9c9f2568e72`, ordered identity `838d3bfd6e380f1379152c2a9aa3c8d6a2a74a581809311f6f5fc67f5a5876a5`, admission `f7e48eec719d2e853222e6ff4b8e42d2eec724f3e666b4886f408e68fd41c38b`.
- Shared V1, official task V2 Parquet SHA256 `4f367588460616b7f276da68ecbbdaa1fe8e46c8b282a2bd050093b1d97d7699`, cutoff 2024-10-17 14:43:57.963 UTC, full evidence, rendered v6 prompt `267b6ba7667fe6e4fbcba33d0fca3e0c63c7afd3033683e027bacdfc1672f4f8`.
- Shared load: fresh ZeroShot R1 ended 11:42:08.593530 UTC, actual overlap 315.854097 s. ZeroShot R2 began 11:45:32.310540 UTC and was still active after Modeling ended; observed overlap through Modeling terminal 1,560.127066 s, independently bounded by a finished native ZeroShot trial at 12:13:36.108866 UTC. Its native job finish is not yet observed. No peer score or finish is fabricated, and differences in actual paired overlap are retained as descriptive limitations.
- [Machine-readable aggregate](modeling-simple-r2.json). Ten exact artifact hashes, provider meter, source/frozen identity and official replay independently verified. R3 and final agreement/economic variation remain pending. Private case ledger and session content remain outside Git.
