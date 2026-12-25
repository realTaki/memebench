# Modeling: Simple Agent · GPT-6 Luna Medium · P&L v3 (static T; seed 42, 200)

**Verified complete, 2026-12-25.** One persistent native Harbor Agent submitted all 200 chronological copy-trading decisions. Independent evaluator and Harbor verifier accepted every decision; exact prompt, model, quota route and resource limits were verified by the native scorer. This historical simulation does not place real trades.

This run used **static pre-fit cutoff T**: model fitting and any live-phase history queries could read only data strictly before the same seeded cutoff. The Agent also received each current signal. The later dynamic-history condition, in which permitted history advances to the current signal time t, is a different experiment. This completed static result remains intact.

[Aggregate and proof hashes](native-direct-pnl-v3-static-simple-seed42-200.json) · [Previous v2 result](native-direct-pnl-v2-simple-seed42-200.md)

| Metric | Actual |
|---|---:|
| Scored / submitted | 200 / 200 |
| Follow / skip | 2 / 198 |
| Follow rate | 1.0% |
| Simulated USD invested | $2.00 |
| Total realized simulated P&L | −$0.220992086 |
| ROI | −11.049604% |
| Timeouts / unanswered | 0 / 0 |
| Fit time (early seal) | 18.278767791 s |
| Shared live time | 729.326851115 s |
| Fit + live | 747.605618906 s |
| Time/task, including fit | 3.73802809453 s |
| Entire Harbor Agent phase | 748.809025 s |

Native Agent phase: 2026-12-25T00:06:43.880197Z through 2026-12-25T00:19:12.689222Z. The 1800-second fit and shared 6000-second live budgets were unchanged; the Agent sealed fit early. The reported time/task uses actual fit-plus-live seconds divided by all 200 accepted signals, excluding preparation and separate verification.

## Native provider, resources and cost

| Metric | Actual |
|---|---:|
| HTTP200 / completed terminal | 414 / 414 |
| Input tokens | 13,053,519 |
| Cached input tokens | 12,996,412 |
| Uncached input tokens | 57,107 |
| Output tokens | 8,281 |
| Reasoning tokens (included in output) | 248 |
| Weighted cache rate | 99.5625% |
| Request cache hit | 413 / 414 |
| Largest single-request input | 55,868 |
| Completed/failed Simple compactions | 0 / 0 |

The same [GPT-6 Luna reference API rates](https://developers.openai.com/api/docs/models/gpt-6-luna) used in the Dec24 report give **$0.13981532 total**, or **$0.0006990766/task** (0.06990766 US cents): 57,107 uncached input × $0.10/M, 12,996,412 cached input × $0.01/M, and 8,281 output × $0.50/M. No request crossed the 272,000-input-token threshold. Cache-write token counts were not reported. The estimate excludes unknown cache-write charges; this was a native subscription run, not an invoiced API bill.

The verified Agent ceiling was 1 vCPU / 6 GiB, with the shared MCP evaluator 2 vCPU / 8 GiB, on a four-core ARM64 Neoverse-N1 host, zero swap. Network was direct provider HTTPS plus internal MCP, not an application-layer provider relay. The Pi ZeroShot peer's completed Agent intervals overlapped fit for 11.525961 s (1 case) and live for 445.379965 s (22 cases, including a crossing case), approximately 63.06% and 61.07% of the respective phases. This is measured temporal overlap, not a measurement of contention or isolated speed.

## Decision and private-session evidence

All 200 ledger rows were actual Boolean submissions for the unique chronological ordinals, exactly matched to the visible session's 200 submission calls (2 true, 198 false). The run kept 833 visible session records, including 413 matched tool-call/result pairs. It obtained 200 current signals, requested 6 history artifacts (110,257 returned rows), and completed 3 native local Bash analysis commands successfully. Every query artifact had an observed maximum event timestamp strictly before T (2024-10-17T14:43:57.963000+00:00); latest was 2024-10-17T14:36:05+00:00. No failed submission, default false fall-through, or late/missing decision is evidenced. The negative P&L is the genuine observed policy result; the record does not establish private reasoning or justify overwriting it with a dynamic-history rerun.

Raw visible session, local query files, command records, decision IDs and provider logs are retained in the completed job's private evidence under owner-controlled retention. They are not published. Only aggregate counts and cryptographic hashes appear here. Earlier prompt versions or subsequent dynamic-history experiments must not be pooled with this result.

## Reproducibility

- Exact execution source: [`d84f812de19c15a93b620c24eb185c720f2827ab`](https://github.com/realTaki/memebench/commit/d84f812de19c15a93b620c24eb185c720f2827ab)
- Task instruction: `paper-aligned-copy-pnl-v3`, rendered SHA-256 `75e64f03dd10439692acf6382896799d4fc53e40b71a7d54f851e1300b6828c8`, template SHA-256 `240a0e708a88d97414b32785dabb874beabe819e0c88ee90921bafb6188680ff`
- Protocol: `local-query-artifact-native-direct-pnl-v4`; seed 42, 200 paper-selected signals, T 2024-10-17T14:43:57.963000+00:00
- Ordered cohort SHA-256: `8e47e6f32f31feaaa30f285ad1322a2263e11f29ebb33689490d204d6cce24f2`

| Private evidence artifact | SHA-256 |
|---|---|
| Batch result | `ac80f3f38bff97f65571828ed797cd7d8e38c0e8713f5f2f6eead9296baf0fae` |
| Durable ledger | `bb2b9107def917e0d609c9a8146c5989c440e063602350c011f729d9d6a9259c` |
| Evaluator receipt | `09c3747a261dfd58dbc35f23b73b23faf5da2b505886d7ed628b6cf318166e4d` |
| Visible session | `3726c80c2a84097310795eafb5934982cd27e06a9d8b166791626fea11b19c93` |
| Provider meter | `d7d7b355ddd875df139a229274a681a387078fad27be4ba18aa6e6f1ea6b5671` |
| Verifier reward | `82a2bcf2dc5451edfe33983675bb43b9d32d3a90207c8bd039bafd8023c72a48` |

The aggregate JSON contains additional proof hashes. No new experiment was executed for this report.
