# Modeling: Codex SDK × GPT-6.2 Sol Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 384 follows (76.8%), 116 skips. Realized P&L **+$54.35** on $775.07 gross capital (7.01% ROI). No timeout or unanswered signal.

| Metric | Current Sol Codex | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 384 (76.8%) | 500 (100%) |
| Gross capital | $775.065081 | $1,054.716186 |
| Realized P&L | +$54.347969 | +$67.332856 |
| ROI | 7.0121% | 6.3840% |

Independent V2 replay matches every evaluator decision. Skips avoided 70 losses ($37.865159), missed 45 profitable signals ($50.850046) and omitted one flat case. P&L was $12.984887 below the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md) with $279.651105 less gross capital. One historical cohort, not causal evidence.

## Native protocol and metering

One persistent native Codex SDK thread with direct subscription OAuth, requested `gpt-6.2-sol` Medium. Full evidence, shared dataset V1 / task V2, seed 42 chronological 500; fit cap 1,800 s and shared live cap 15,000 s. Progressive point-in-time history and keyset pagination; all 500 accepted time/block boundaries verified. Agent 1 CPU/6 GiB; shared MCP 2 CPUs/8 GiB; resource caps verified. Official native search disabled and observed false.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 766.882571 s |
| Live | 1,027.699121 s |
| Mean live time/task | 2.055398 s |
| Mean fit + live/task | 3.589163 s |
| Native SDK requested/completed turns | 1 / 1 |
| Aggregate input / cached input / output | 6,778,444 / 6,680,815 / 37,670 |
| Input-weighted cache hit | 98.559714% |
| Reasoning output component | 15,485 |
| Base API-equivalent estimated total | $1.2400395 |
| Base API-equivalent task cost | 0.248008¢ |

Pinned Sol reference rates (USD per million uncached input $2, cached input $0.10, output $10) estimate base API equivalents, not billing. The SDK reports only whole-turn usage; provider-returned model, individual HTTP statuses/requests, maximum individual request size, applicable long-context premiums, and cache-write TTL unobserved. No native SDK incomplete turn or observed terminal failure. Native compaction telemetry not exposed; no fabricated zero count.

## Local model and observed evidence

The agent wrote local fitting/prediction code, retained two Joblib model artifacts, and called its local prediction client once on all **500 distinct live signals**, all resulting in exit zero. Actual retained source shows fit/load/predict and persistence. Models were not executed or deserialized for audit. All 500 current-signal and submit-follow events independently match the evaluator.

The trace includes 2,608 tool starts, 2,607 matched results (one live command without recorded end). There were 1,032 history queries (14 fit, 1,018 live), 561 command starts (51 fit, 509 live, one after completion), 7 nonzero fit exits, and no observed nonzero live result. 1,032 query artifacts (962,309,432 bytes) and 302 work files (1,874,131,474 bytes). Each live signal has measured history and local prediction. The observed strategy is evidence of execution, not a causal attribution of outcome.

## Reproduction

- Job `copy_trading_modeling-30776cffebd2`; [actual pinned source 069c038](https://github.com/realTaki/memebench/tree/069c03895f8958f354b511263cd5e0ea80401c66); [formal analyzer](https://github.com/realTaki/memebench/blob/0ba5456c9abcb53a65eb2ade212bc629b385cad3/experiments/native_score.py).
- Batch SHA-256 `424f79e188b0d4c0ed760793ad35f52d1c8fa9a4b486ef35ac40568132c62dd8`; plan `b6b3cf586faa20998ee507881126626db722df91a27231aa7f9a97cacb6bdf9a`; evaluator `e407cbd5db93605c93ac5dd69f496777831ce8b64631fc3f658d74307efd064e`; ledger `f371123727ca283d05b7e45b089c33136b228365b8e5dd26caf189b25aa3df2f`; accepted-time receipt `dab6b69997792ea42687e9148bb583ef7d5d281e58de1d7a853243673fe949c4`; server roster `42c255b7a086b24eefe2447ada81807032635981a9351823bddf742c0057ef53`; admission `20a5a481d2dd4b227b5801027fd2f6c0b4843714635d29ca4be75aa0a7840865`; resource `d82ef67526164e9ab465cd8b1f712d9788ea29d0ab96dec85a18b922e25f016a`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v6-dynamic-sol-codex-seed42-500.json). Matching [old 200-case report](native-direct-pnl-v6-dynamic-sol-codex-seed42-200.md) remains archived. No raw decisions or private session text released.
