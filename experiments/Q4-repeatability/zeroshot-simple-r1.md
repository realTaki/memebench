# Q4 · ZeroShot 200 · Simple Agent + Luna Medium · R1

**Verified individual repetition 1 of 3.** Fresh 200/200 scored cases, 199 answered and one genuine 300-second timeout; 74 follows (37.0%), $135.178822 gross capital, **+$12.171632** realized P&L and 9.004097% ROI. This individual run is not a three-repeat estimate or a new mainline leaderboard point.

| Metric | ZeroShot R1 | Same-roster all-follow |
| --- | ---: | ---: |
| Scored | 200 | 200 |
| Answered / timeout | 199 / 1 | — |
| Followed | 74 (37.0%) | 200 (100%) |
| Gross capital | $135.178822 | $402.458056 |
| P&L | +$12.171632 | +$29.171245 |
| ROI | 9.004097% | 7.248270% |

R1 realized $16.999613 less absolute profit than the identical-roster all-follow reference, with lower capital. The independent native analyzer, Q4 frozen-identity check and official V1 replay all passed exactly 200/200 selected cases.

## Fresh execution and the genuine timeout

The original attempt `29247669d7a7` stopped at question #153 with an explicit opaque native `invalid_request_error`; its 152 accepted prefix answers are excluded from Q4 scoring. Fresh R1 `4ee84d0c3e3a` independently started from question 1 under the same frozen instruction, participant image, source signature and official cohort. No old answer, partial-score splice, retry selection or reused core trial entered the selected result.

One fresh native Simple + GPT-6 Luna Medium Agent per question, direct subscription OAuth, full evidence and seed 42 paper cohort. The actual #46 timeout consumed 300.099562 seconds of observed Agent phase; the scorer recorded unanswered, no-copy and $0, not an intentional false submission. Five HTTP200 events occurred on that trial, four completed Luna responses with reported usage, and one missing terminal event of unknown usage. The normal cap case was retained, not rerun.

| Measurement | Actual |
| --- | ---: |
| Selected Agent phase total | 4,919.104603 s |
| Mean / median Agent phase per scored task | 24.595523 / 16.938328 s |
| Answered-only mean Agent phase | 23.211081 s |
| Selected native HTTP200 / exact Luna completed terminals | 800 / 799 |
| Reported input / cached / output | 5,605,088 / 3,985,573 / 85,433 |
| Cache token hit rate | 71.106341% |
| Max individually metered input | 15,423 |
| Reference API-equivalent selected reported cost | $0.24452373 |

All observed HTTP statuses were 200; one terminal is unknown and no compaction was observed. The cost includes the four metered responses from the timeout but not the missing terminal's unknown usage or the abandoned prior attempt. Pinned standard rates USD/million uncached $0.10, cached $0.01, output $0.50; not actual subscription billing.

Actual selected tool calls included 242 market summaries, 147 token/wallet history queries, 58 local-shell invocations, 199 explicit submit calls, 202 comment-bot calls, 48 replies, 53 wallet specialist, 12 coin specialist and eight timing specialist requests. Tool invocation does not establish evidence consumption or hidden reasoning.

## Reproducibility and load

- Exact immutable execution and MCP source [e284ace](https://github.com/realTaki/memebench/tree/e284acee307c03f9dbe74f228c9f45e266e09d71); source signature `84985577c37e216e01a13f09691be9e10d726074fc6d2f9e402747b7d1c7220a` matches the original frozen executable condition. [Profile](../../benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/config.json), SHA256 `6b686c3815ea6156eacab0307e6dc861ad8a63a8736b6f8796dd99d2c98c1891`.
- Job `copy_trading_zeroshot-4ee84d0c3e3a`, actual start 2026-12-27 09:38:20.078970 UTC, terminal 11:42:08.593530 UTC. Batch `fb4aa737b203b7e30f27a1f9aac2f5b091abad7f1bff8b03b494a0f84d166fea`, ledger `28a0e9216f3ebceb336678d43b3843de2bb6df49f1d376e715deb81f2123c03d`, plan `ab8f78d34a80f47c34e04603867bd1d1c8bc41c97029846771234177718ed46f`, aggregate `fb7fa5494e2dc3ce8eb28593f3bbde76ccb1376d028c9864ddd95031763b4260`, server admission `6374e5938a99be4ce3be130660bcc82a4b01fee9819def19f54a1559d0d93c80`, ordered cohort `8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51`.
- Shared and task V1 datasets; exact initial metadata proof `4970d914091f5c98440f15f846e1f11414a90fcf9ef2821798d373e3a161f891` and unchanged v5 task prompt `0e1c13073630b40771a4c1a2c69f49a6a7363e99f1a26b85c1f1a75b3e01969b`.
- The staggered peer Modeling R2 actually began 11:36:52.739433 UTC, giving 315.854097 s of observed overlap through ZeroShot's terminal. Its native finish was not yet observed at report time. The full paired-peer record remains pending its own terminal receipt; no guessed finish or peer score is included.
- [Machine-readable aggregate](zeroshot-simple-r1.json), nine artifact hashes, actual provider meter, exact V1 replay and frozen profile identity independently verified. R2/R3 and matched repeat agreement remain pending. Raw case IDs and session content stay private.
