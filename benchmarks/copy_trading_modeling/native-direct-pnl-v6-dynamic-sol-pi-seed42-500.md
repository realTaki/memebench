# Modeling: Pi × GPT-6.2 Sol Medium · 500 cases

**Result:** 500/500 explicit accepted decisions, 344 follows (68.8%), 156 skips. Realized P&L **+$88.43** on $730.22 gross capital (12.11% ROI). No timeout or unanswered signal.

| Metric | Current Sol Pi | Same-roster all-follow |
|---|---:|---:|
| Scored cases | 500 | 500 |
| Followed | 344 (68.8%) | 500 (100%) |
| Gross capital | $730.216887 | $1,054.716186 |
| Realized P&L | +$88.430536 | +$67.332856 |
| ROI | 12.1102% | 6.3840% |

Independent V2 replay matches all 500 evaluator decisions. Skips avoided 96 losing signals ($72.451825), missed 60 winners ($51.354145), and omitted no flat outcomes. Compared to the [same-roster all-follow reference](all-follow-paper-seed42-500-v2.md), observed P&L was +$21.097680 with $324.499298 less gross capital. This is one historical cohort, not evidence of causal superiority or future profitability.

## Native execution, timing and cost

One persistent native Pi Agent with direct subscription OAuth, exact returned `gpt-6.2-sol` Medium. Full evidence, shared dataset V1 / task V2, seed 42 chronological 500, fit cap 1,800 s and shared live cap 15,000 s. Progressive point-in-time history and keyset pagination; all 500 accepted time/block boundaries independently verified. Agent 1 CPU/6 GiB, shared MCP 2 CPUs/8 GiB, resource receipt true.

| Measurement | Actual |
|---|---:|
| Fit voluntarily sealed | 875.002329 s |
| Live phase | 1,121.752730 s |
| Mean live time/task | 2.243505 s |
| Fit + live/task | 3.993510 s |
| Exact native Sol terminal responses | 153 |
| Input / cached input / output | 7,719,630 / 7,633,762 / 38,961 |
| Input-weighted cache hit | 98.887667% |
| Max individually metered input | 85,412 |
| Base API-equivalent estimated total | $1.3247222 |
| Base API-equivalent task cost | 0.264944¢ |

Pinned Sol rates (USD/million uncached $2, cached $0.10, output $10); every individually metered request was below the long-context threshold. Estimate includes observed terminal input/output for fit and live, not actual subscription billing. Pi does not expose HTTP status; do not infer a zero rate-limit count. No missing or incomplete terminal or reported compaction event.

## Model-driven local execution

The Agent itself wrote fit and live code, retained five fitted model files, and used its local shell to run its own driver against the **same authorized evaluator MCP**. It issued 30 direct native follow submissions, followed by 470 accepted submissions made by the local driver. These two disjoint sets exactly reconstruct the 500 trusted evaluator decisions with no duplicate or synthesized submission. Every driver's accepted timestamp and block matches the trusted accepted-times receipt. The two observed driver invocations both ended successfully. No saved model was rerun or deserialized during audit.

The native trace contains 156 matched tool starts/results, including 64 shell calls (61 exit zero, three nonzero), seven history queries in fit and three direct in live. Those counts are only the harness-visible tools: the local driver also made its own legitimate point-in-time MCP calls. There are 950 retained evaluator query Parquet artifacts (878,757,432 bytes) and 36 local work artifacts (1,525,836,344 bytes). The actual retained source calls fit/load/predict and current-signal/history/submit functions. This observed strategy explains how 500 decisions were issued with only 153 model-response terminals; its causal effect on returns is not established.

## Reproduction

- Job `copy_trading_modeling-59afb056460b`; [actual pinned source d45ca02](https://github.com/realTaki/memebench/tree/d45ca024f72111f5d8d35ed38d8f066512d4b712); [formal analyzer](https://github.com/realTaki/memebench/blob/069c03895f8958f354b511263cd5e0ea80401c66/experiments/native_score.py).
- Batch SHA-256 `48a412f19c7b217909a025ed63b830b4b9a227b34b91140b45ced7451a3736a9`; plan `605d4e9b052f3f752b3f29c329c73a29cd765daa02413ea4abe1dd1dd9c54053`; evaluator `7a574f9f0508f958555008872ebf35129f758cf46dc96848ab2af66cf4fba428`; ledger `04e504c1f507b0ea9cebd64ebe48d223e71a3ff77432440bc587a40d8b249a5a`; accepted-time receipt `5d6a88fe4c73a62b9f8bc4772dfccec5bb587549497babd1433fccf12704de79`; server roster `ce8a4aa4446ad828bc1cff109fa5d1a31052820aefb294651d00d9e3a58d46af`; admission `c7a5eabdd9cb5944c03cad61f8864758c337cd32f960d202cc7d763d45d62def`; resources `69dc5429f8f5462c4c0002cef94b8b20a725f6fbf21ccdae60352f3a26e9f946`.
- [Machine-readable aggregate and verified evidence](native-direct-pnl-v6-dynamic-sol-pi-seed42-500.json), including source commitments for the retained model and driver. Matching [old 200-case report](native-direct-pnl-v6-dynamic-sol-pi-seed42-200.md) remains archived. No raw decisions or private session text released.
