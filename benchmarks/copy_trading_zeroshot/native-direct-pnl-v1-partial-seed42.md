# Historical direct-native Luna Medium P&L v1 (incomplete)

This is a **23-case historical prefix**, not a completed 200-case benchmark or leaderboard point. The owner stopped the running Simple Agent queue at a verified trial boundary on 2026-12-24 22:57:16 UTC to change the execution topology and subsequently requested an updated task instruction including optional paper references. All 23 original native receipts are retained; the new instruction version starts a distinct cohort and does not mix these answers with the later version.

- Configuration: `simple-agent+GPT-6-Luna-Medium`, native subscription direct, no provider relay; independent Agent per task, 300 s per question; standalone MCP 2 CPUs/8 GiB, Agent 1 CPU/6 GiB.
- Native task instruction version: `paper-aligned-copy-pnl-v1`, SHA-256 `6d55c0b2dfde2f0f620e044fd6efe7c965f0688d1fa696804c9fc009a000d1c3` (confirmed by all 23 successful adapters).
- Runtime source: [e090378](https://github.com/realTaki/memebench/commit/e090378ad687925c9f8689bd148403ccd318a907).
- Requested roster: seed 42, N=200, paper subset; ordered queue SHA-256 `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`. Actual accepted ordinals 1–23; there was no observed provider call for any subsequent ordinal.
- Native job: `copy_trading_zeroshot-2624cc87898b`; plan SHA-256 `2495669b381c743d94e46e67ad79f1a15d1cd240456c98e7e4ea9172098d24ad`; privately retained original job summary SHA-256 `c1851d97debbcc731236c12a04559aa562fdc7e83d711798b972a95eaf3ede51`.

| Actual accepted-prefix metric | Value |
| --- | ---: |
| Timely Boolean / requested | 23 / 200 |
| Follow / skip | 5 / 18 |
| Gross buy (USD simulated) | 10.410556 |
| Realized P&L (USD simulated) | +0.863724 |
| Return (P&L / gross buy) | +8.2966% |
| Agent phase total (s) | 578.531 |
| Agent time/task (mean, s; excludes setup/build) | 25.154 |
| Agent time/task (median, s) | 21.834 |
| Actual terminal provider responses / HTTP200 | 102 / 102 |
| Reported input / output tokens | 714,791 / 11,767 |
| Cached input / metered input | 461,265 / 714,791 (64.5315%) |
| Native errors / true timeouts in accepted prefix | 0 / 0 |

The matching 23 historical relay/profit-sign trials also followed five signals (four matched decisions differed in direction), with +2.694498 USD simulated P&L, 48.773 s median Agent phase, 1,544,837 input and 47,112 output tokens. This is a descriptive matched-prefix observation, not an isolated effect estimate: prompt objective and provider path differ, and the sample is incomplete. The remaining tasks were intentionally not executed under this instruction. Private evidence and all actual spend remain available; no synthetic or missing answers are substituted.
