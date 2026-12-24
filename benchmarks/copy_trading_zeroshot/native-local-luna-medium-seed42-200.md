# Copy Trading ZeroShot: native Harbor, Luna Medium (seed 42, 200 cases per harness)

Completed local exploratory comparison, 24 December 2026 (UTC). All three arms had the same exact 200 ordered sample IDs, task release and actual provider-returned model ID gpt-6-luna (server revision not reported). **600/600 case outcomes resolved: 599 timely submitted Boolean answers and one explicitly reviewed unresolved-runtime no-answer.** This is a paper-trading local evaluation, not live trading, a hosted Kaggle run, or a leaderboard addition.

## Results

| Harness | Answered | Timeout | No answer | Follow | Gross buy (USD) | Realized P&L (USD) | Return |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Simple](simple-agent+GPT-6-Luna-Medium/native-local-paper-seed42-200/results.json) | 200 | 0 | 0 | 77 | 168.952354 | +6.599927 | +3.9064% |
| [Pi](pi-agent-session+GPT-6-Luna-Medium/native-local-paper-seed42-200/results.json) | 200 | 0 | 0 | 104 | 220.498840 | +3.353444 | +1.5208% |
| [Codex SDK](codex-sdk+GPT-6-Luna-Medium/native-local-paper-seed42-200/results.json) | 199 | 0 | 1 | 109 | 211.108658 | +21.828162 | +10.3398% |

Codex ordinal 108 produced no sealed answer. It was an unresolved original runtime error, not a model choosing to skip. The existing score rule accounts for it as a zero-trade no-answer, with no second attempt. Excluding that unresolved case gives 199 submitted cases and leaves realized P&L, gross buy and return unchanged because the excluded row is zero trade; this is a coverage sensitivity check, not a new prediction.

## Model usage and timing

Provider tokens come from unique actual terminal receipts, including the reviewed Codex no-answer. Cache token hit rate = cached input / reported input; request hit rate = responses with nonzero cache reads. Excluded infrastructure attempts are separate. Maximum context is the largest measured single-request input, not cumulative case input.

| Harness | Requests | Input tokens | Output tokens | Cached input | Cache token hit | Cache request hit | Max request input | Case input median / p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Simple | 2,469 | 14,161,064 | 451,622 | 9,113,991 | 64.36% | 77.44% | 14,573 | 68,070 / 106,525 / 154,482 |
| Pi | 1,901 | 17,563,007 | 285,784 | 13,165,223 | 74.96% | 94.16% | 83,573 | 72,982 / 192,409 / 1,159,491 |
| Codex SDK | 1,991 | 31,632,050 | 313,919 | 26,110,004 | 82.54% | 96.69% | 34,467 | 102,615 / 331,151 / 427,518 |

| Harness | Agent phase mean / median / p95 / max (s) | Full native trial mean / median / p95 / max (s) | Trial-hours sum | Elapsed hours incl. recovery | UTC first → last |
|---|---:|---:|---:|---:|---|
| Simple | 49.89 / 48.44 / 66.67 / 103.06 | 63.03 / 61.31 / 83.73 / 116.57 | 3.501 | 3.992 | 05:46:49 → 09:46:22 |
| Pi | 32.59 / 31.48 / 64.42 / 93.35 | 45.58 / 44.35 / 77.31 / 104.69 | 2.532 | 2.955 | 07:43:09 → 10:40:29 |
| Codex SDK | 34.37 / 28.75 / 58.94 / 73.16 | 46.63 / 40.96 / 70.88 / 88.18 | 2.591 | 2.848 | 10:44:19 → 13:35:14 |

The native Harbor Agent phase is the 300 s answer budget. Preparation and verifier time are outside the answer window and included in full native trial time. All arms used the same 4-vCPU ARM64 local host, with a job-scoped MCP capped at 2 vCPU / 8 GiB and a fresh participant at 1 vCPU / 6 GiB; read-only query artifacts were local, and no cross-case agent state or full dataset was mounted into the participant. Simple and Pi partly overlapped; Codex ran alone. Timing is observational, **not a controlled isolated latency comparison**; model latency and cache state also contribute.

## Faults and accounting

| Harness | Excluded infrastructure attempts | Measured provider requests | Known input / output tokens in excluded attempts | Missing terminal usage | Included unresolved runtime |
|---|---:|---:|---:|---:|---:|
| Simple | 3 | 24 | 132,749 / 4,340 | 0 | 0 |
| Pi | 2 | 7 | 32,706 / 965 | 2 | 0 |
| Codex SDK | 0 | 0 | 0 / 0 | 0 | 1 |

- Simple: original ordinals 15, 18 and 19 had positively evidenced transport/reader-lifecycle failures; original attempts excluded and separately metered, then each recovered once. Its original raw historical cgroup swap-max measurements remain intact; a hash-bound host no-swap review independently verified the 183-case final segment, including 164 affected receipts.
- Pi: original ordinals 25 and 69 had explicit upstream HTTP 200 response.failed terminals; each recovered once. Two failed-terminal usages were not reported; the known token count is not a complete cost estimate.
- Codex: original ordinal 108 had 16/16 completed HTTP 200 provider responses (241,768 input / 2,787 output, 201,002 cached input), 20/20 closed MCP queries and three successful local reads. No sealed Boolean, positive infrastructure cause or native verifier success was established; the earlier adapter lost the exact SDK structural fault code. Its unresolved runtime no-answer remains in the reported cohort and actual token usage, not excluded as a retry. Ordinal 109 was canceled before Agent start and received its first actual attempt in the continuation.

## Local analysis and trajectory evidence

Distinct trial IDs, not command totals. A local read or shell invocation is not proof of numerical modeling. Detailed command collection started with Codex; the original Simple/Pi command arguments, outputs, exit states and exact per-trial computation are unobservable from their retained counts.

| Harness | Distinct trials with local-tool receipt | Native read trials | Native Bash / shell trials | Detailed command trace coverage | Distinct explicit Python trials / successful |
|---|---:|---:|---:|---:|---:|
| Simple | 200/200 | unobservable | 200/200 | not collected | unobservable |
| Pi | 200/200 | 153/200 | 106/200 | not collected | unobservable |
| Codex SDK | 191/200 (actual command trace) | not a separate native type | 191/200 | 200/200 | 12 / 12 |

Codex retained 498 matched command start/end pairs from 191 distinct trials, including 18 explicit Python-shaped commands (1 nonzero exit) and 3 distinct trials with successful explicit statistics/sum-shaped commands. The 12 nonzero command exits are distinct from benchmark infrastructure failures. The audited MCP page counts were 3,789 / 3,342 / 2,011 for Simple / Pi / Codex. Available dispatch/completion event streams closed 3,530/3,530 in Simple (186/200 trials instrumented), 3,342/3,342 in Pi and 2,011/2,011 in Codex (both 200/200 instrumented). Earlier Simple event-level detail was not captured; the page audits are retained. Bounded redacted traces omit raw commands, prompts, private argument values and raw outputs; unobserved computation is not zero.

### Matched ordinal examples

- **#9 (all three intentionally returned false).** Simple issued 20 query pages (1,276 returned rows) and four local shell calls; Pi issued 10 pages (110 rows) and eight native reads. Their exact computations are unobservable. Codex issued 25 pages (979 rows) and five commands. One 1,577-byte cat stdout SHA-256 matched two identical wallet-rolling-return query artifacts byte-for-byte. A later wallet Python command shape included JSON, statistics, mean, median and sum (exit 0, 266 bytes output). This confirms acquisition, reading and successful computation, but not which exact file the Python command consumed or its private numeric conclusion.
- **#109 (disagreement).** Simple issued 19 pages and three shell calls, returned false; Pi issued nine pages and eight reads, returned true (−$0.134358 paper P&L). Codex issued 22 pages (1,215 rows), made three successful local reads, a successful coin Python JSON-loop command (3,287 bytes output), then a parent read and submitted false ($0). Evidence-use differences are observed, not proven causal to the decision.
- **#108 (unresolved, not deliberate skip).** Simple returned false after 17 pages and four shell calls; Pi returned false after 28 pages, eight reads and five Bash calls; Codex had 20 closed queries, three successful cat commands and 16 completed provider calls, but no sealed answer. The runtime cause is unobservable; original unresolved accounting is retained above.

## Reproduction and provenance

- Exact common ordered roster SHA-256: 8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51. Dataset and task releases: takiwang/memebench v1 and takiwang/memebench-copytrading-task v1 (authorized input access required). [Native entry, isolation, provider path and recovery rules](../../tasks/_harbor/README.md); [task scoring](../../tasks/copy_trading_zeroshot/). No raw dataset, credentials, private sample IDs or per-case decision/trace data are published. Original native receipts remain intact; these hashes bind the audited private evidence.

| Harness | Actual harness version | Original roster source | Execution source lineage | Native batch SHA-256 | Decision ledger SHA-256 |
|---|---|---|---|---|---|
| Simple | 1.8.0 | [70e3a43](https://github.com/realTaki/memebench/commit/70e3a43557ef4edca4677a06861105106d81e06d) | [70e3a43](https://github.com/realTaki/memebench/commit/70e3a43557ef4edca4677a06861105106d81e06d), [ac8cd9e](https://github.com/realTaki/memebench/commit/ac8cd9e16bf9cb51ea94fbee7aa33e90a58579a0), [d8008d9](https://github.com/realTaki/memebench/commit/d8008d9763c748f7410ad337855c814348c24370) | 03d61c08f6ef3557562249c5a07ee2359788b7825fe8cf1d44e1d7afd7da27e1 | 1204a8d9d154a7ff782ba911ba5141690e49221d49fdee4f62b180dcad854108 |
| Pi | 1.8.0 | [d8008d9](https://github.com/realTaki/memebench/commit/d8008d9763c748f7410ad337855c814348c24370) | [d8008d9](https://github.com/realTaki/memebench/commit/d8008d9763c748f7410ad337855c814348c24370), [e2ab835](https://github.com/realTaki/memebench/commit/e2ab8351c1e2bfaee2011cee6a83e0c8d48d6686) | a317c3f3e56912176d59dc0af092746ea0f17f1ae85bb586848dac4326d59ef9 | 63a056b23da3137aa6037e406456cb758919c423dc4d4c79ae61c072f13e6a34 |
| Codex SDK | 0.174.0 | [e570c87](https://github.com/realTaki/memebench/commit/e570c875b374b75cf262fcd376c3d6524f4aa93b) | [d87756d](https://github.com/realTaki/memebench/commit/d87756dd0468808a441e6e9b5b01c3287767fa19), [e570c87](https://github.com/realTaki/memebench/commit/e570c875b374b75cf262fcd376c3d6524f4aa93b) | 7330e488bfd6f7b3c14c0995e09e987ff32f398ce96fed6272387463b1ac3f95 | 50df9c8ad872a0126ddb50679fe18d8e4c7488b54a18b95ae889cb0dbf57ae64 |

Source boundaries are part of the evidence: early Simple/Pi lack detailed command traces; Codex collected them after the host-only observation/recovery patch. The later structured Codex fault-receipt change improved error visibility and unresolved-outcome accounting, not model prompt, data access, harness strategy or deadline. Original source lineage and receipts remain separately preserved.

To run another equivalent local cohort after obtaining the authorized releases and configuring the supported subscription route (Harbor 0.15.0), run the relevant per-harness run.sh with --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200. The linked per-arm results.json files are unchanged schema-valid economic aggregates. This is an owner-local native cohort, not independently rerun by an outside reviewer or claimed as a Kaggle-hosted/public leaderboard result. No per-case inference was repeated to build this report.
