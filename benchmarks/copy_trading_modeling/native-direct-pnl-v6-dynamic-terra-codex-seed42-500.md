# Modeling: Codex × GPT-6.1 Terra Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 455 follows (91%), 45 skips. Realized P&L **+$62.28** on $988.27 gross capital (6.30% ROI). No timeout or unanswered signal.

| Metric | Current Terra Codex | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 455 (91%) | 500 (100%) |
| Gross capital | $988.265630 | $1,054.716186 |
| Realized P&L | +$62.276985 | +$67.332856 |
| ROI | 6.3016% | 6.3840% |

Independent task V2 replay matches all 500 evaluator decisions. Skipping avoided 25 losing signals ($18.166340), missed 18 winning signals ($23.222211), and omitted two flat outcomes. Compared with the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md), P&L was $5.055871 lower on $66.450556 less gross capital. This is one historical cohort, not evidence of causal superiority or future profitability.

## Native execution, timing and cost

One persistent native Codex SDK Agent, direct subscription OAuth, requested `gpt-6.1-terra` Medium. Full evidence; shared dataset V1 / task V2, seed 42 chronological 500; fit cap 1,800 s, shared live cap 15,000 s. Progressive point-in-time history and keyset pagination; all 500 accepted time/block boundaries verified. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB, resource receipt true.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 871.203320 s |
| Live phase | 4,436.300067 s |
| Mean live time/task | 8.872600 s |
| Fit + live | 5,307.503387 s |
| Fit + live/task | 10.615007 s |
| Native SDK requested/completed turns | 1 / 1 |
| Input / cached input / output | 4,615,768 / 4,586,854 / 8,537 |
| Input-weighted cache hit | 99.373582% |
| Short-rate reference API-equivalent estimated total | $0.3009417 |
| Estimated task cost | 0.060188¢ |

Pinned Terra reference rates (USD/million uncached $1, cached $0.05, output $5) applied to the entire native SDK aggregate yield the base estimate. Individual request lengths, returned provider model identity, HTTP response counts, compaction counts and cache-write TTL are not exposed, so a long-context adjustment cannot be verified. Not an actual subscription bill. The native SDK explicitly completed the one requested Terra turn with official web search disabled/observed false, no failed, interrupted or missing turn.

## Observed session behavior

The native trace contains 2,023 matched tool calls/results; 6 history queries in fitting and 502 in live, 3 local commands in fitting and 503 in live (all exit zero). There are 503 current-signal claims, 500 explicit follow submissions, and every submission boolean and ordinal matches the trusted ledger exactly. All 500 live signals had history and local command calls; no tool-result errors. The extra claims do not represent additional scored signals. There are 508 retained evaluator query files (596,716,488 bytes) and three local work files (5,077,591 bytes). Longest identical decision streak was 36 consecutive follows. Maximum recorded history-query wall time was 134.066 s and local command wall time 34.802 s. These are observed behavior and latency, not proof of a causal effect on returns.

## Reproduction

- Job `copy_trading_modeling-7f806aeaaa54`; [actual pinned source 0918d87](https://github.com/realTaki/memebench/tree/0918d87f6cc2891833df6deed47caf7b7a550b5f); [formal analyzer](https://github.com/realTaki/memebench/blob/4eb52d48cc513476e2e1b391cf94de6da89a7bc8/experiments/native_score.py).
- Batch SHA-256 `67fc028f21818b182c0980a43699808ec50e7f400d6602439726c8d8d673a97d`; plan `035726f95d4884659b3f2e10d39eea41a77ef7881cc5c2bbd23c7d80adc5d579`; evaluator `15b982bf6902d94604642f220f2181013e28664e0b971af8ef2fb0355c5cb5a2`; ledger `db4f4ab9b00f4755689fa712e0e47dc5b2bf24360af9dc6d61015ab42781b84b`; accepted-time receipt `29e17f4f98105693450539f8d6c544d66eec171c6f598e7516356a872e8e702c`; server roster `88961d419b6924cb5efeb0e363a39a0d0731d47b68f674fa6c8021b2cae12dc5`; admission `e82c4013fa19b23056162937b91cda17d6206c5abd809e9a0ae4273e3a99f4e2`; resources `997fa9b2e61afac78bdb5225ac353dfbd742c389cded6976962ab7e0045452c1`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v6-dynamic-terra-codex-seed42-500.json). Matching [old 200-case report](native-direct-pnl-v6-dynamic-terra-codex-seed42-200.md) remains archived. No raw decisions or private session text released.
