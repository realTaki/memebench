# Copy Trading Modeling benchmark runs

The [task](../../tasks/copy_trading_modeling/README.md) draws a seeded time split, fits once for up to 30 minutes, then evaluates N chronological signals in a shared 30 × N second live window. One Agent and its local fitted state persist throughout.

| Model (medium) | Simple Agent | Pi Agent Session | Codex SDK |
|---|---|---|---|
| GPT-6-Luna | [run](simple-agent+GPT-6-Luna-Medium/run.sh) | [run](pi-agent-session+GPT-6-Luna-Medium/run.sh) | [run](codex-sdk+GPT-6-Luna-Medium/run.sh) |
| GPT-6.1-Terra | [run](simple-agent+GPT-6.1-Terra-Medium/run.sh) | [run](pi-agent-session+GPT-6.1-Terra-Medium/run.sh) | [run](codex-sdk+GPT-6.1-Terra-Medium/run.sh) |
| GPT-6.2-Sol | [run](simple-agent+GPT-6.2-Sol-Medium/run.sh) | [run](pi-agent-session+GPT-6.2-Sol-Medium/run.sh) | [run](codex-sdk+GPT-6.2-Sol-Medium/run.sh) |
| GPT-6.3-Astra | [run](simple-agent+GPT-6.3-Astra-Medium/run.sh) | [run](pi-agent-session+GPT-6.3-Astra-Medium/run.sh) | [run](codex-sdk+GPT-6.3-Astra-Medium/run.sh) |
| Step-5 (offline only) | [run](simple-agent+Step-5-Medium/run.sh) | [run](pi-agent-session+Step-5-Medium/run.sh) | [run](codex-sdk+Step-5-Medium/run.sh) |

Default `--seed 42 --size 200 --paper-sample` (use `--no-paper-sample` for all eligible post-cutoff cases); use `--dry-run` to validate the private roster without inference. Historical non-native launch methods have been removed; the current profiles are the same native Harbor task entry. See the [shared Harbor infrastructure](../../tasks/_harbor/README.md) and [Modeling task](../../tasks/copy_trading_modeling/README.md) for data and runtime setup.


## Completed dynamic v6 runs

| Harness / model | Scored | Followed | P&L | ROI | Report |
| --- | ---: | ---: | ---: | ---: | --- |
| Simple Agent / GPT-6 Luna Medium | 200 | 0 | $0.00 | N/A (no capital) | [Report](native-direct-pnl-v6-dynamic-simple-seed42-200.md) · [Aggregate](native-direct-pnl-v6-dynamic-simple-seed42-200.json) |
| Pi Agent Session / GPT-6 Luna Medium | 200 | 15 | −$1.89 | −8.08% | [Report](native-direct-pnl-v6-dynamic-pi-seed42-200.md) · [Aggregate](native-direct-pnl-v6-dynamic-pi-seed42-200.json) |
| Codex SDK / GPT-6 Luna Medium | 200 | 5 | +$2.05 | +40.90% | [Report](native-direct-pnl-v6-dynamic-codex-seed42-200.md) · [Aggregate](native-direct-pnl-v6-dynamic-codex-seed42-200.json) |
| Simple Agent / GPT-6.1 Terra Medium | 200 | 152 | +$62.58 | +24.68% | [Report](native-direct-pnl-v6-dynamic-terra-simple-seed42-200.md) · [Aggregate](native-direct-pnl-v6-dynamic-terra-simple-seed42-200.json) |

Modeling v6 uses progressive as-of visibility with chronological keyset history pagination. These completed groups are distinct from all retired conditions and from ZeroShot. All-follow reference remains separate.

## Simple Agent provider fault recovery (new execution source)

The Simple reference loop retries only an unfinished native provider turn, not an accepted `submit_follow`. It keeps the same process, native model, session/cache key, current input and local files. Up to three automatic retries follow the original provider's Retry-After/reset, or bounded 2/4/8 s backoff when no delay is given. Known quota, permission and other permanent refusals stop rather than retrying, changing accounts or using a different model. No partial response is executed as a tool call.

After exhausting automatic retries (or a requested delay longer than 60 s), the process enters an operator hold. An explicit unclassified HTTP-200 SSE error with no Response terminal also enters an immediate operator hold rather than assuming a transient. The operator should check ordinary provider availability before granting one retry; known account, permission, policy, and invalid-request denials do not enter this hold. The request remains unfinished and unmetered if the provider supplied no usage. These waits and retries **consume the unchanged original fit/live budget**. Harbor's outer 1,800 + 30N second Agent timeout remains in force, and the evaluator's remaining phase time may expire sooner. A destroyed process is not resumable by this mechanism. A fit deadline still advances to live as before; a provider reset is not shortened across that phase transition.

For a real running Simple Modeling job, check the host-mounted private `session.jsonl` for the latest `provider_recovery` event with `status=paused`, the process PID, accepted count, phase, and `retry_not_before`. Confirm the named job's exact main container and its Node `/opt/memebench/tasks/copy_trading_modeling/agent/run.mjs` process (`docker top <exact-main-container> -eo pid,args` and `docker exec --user agent <exact-main-container> cat /proc/<container-PID>/cmdline`; the latter must match the logged PID and the native Modeling runner). Only then use the existing Docker management entry to send:

- `docker exec --user agent <exact-main-container> sh -c 'kill -CONT "$1"' sh <verified-container-PID>` to continue the same unfinished request; it will still wait until the provider permits it.
- `docker exec --user agent <exact-main-container> sh -c 'kill -TERM "$1"' sh <verified-container-PID>` to abort that paused run and keep the incomplete private evidence.

Do not send these to a healthy run, restart the container, or change the Agent's answer, input, provider, credentials, or strategy. Resume grants one manual retry; after a manual hold, another unresolved stream failure waits for another operator decision. The session records failures, waiting, pause/resume/abort, retry counts and measured outage duration separately. HTTP/terminal token metering still records actual attempts, including failure; no time is silently credited back. Pi and Codex retain their own native retry behavior.

No-model regression: `node tasks/tests/test_modeling_provider_recovery.mjs` (existing pinned npm dependencies installed). The new Simple runtime source and any actual recovery events must accompany results; earlier completed groups are not rerun merely because this repair landed.

## Retired fixed-T executions

The owner retired the following completed groups on 2026-12-25. The live-stage history interface remained fixed at the fit cutoff T instead of advancing to each current signal time t; the scores are not valid for the intended Modeling comparison. Their published result files and independent private evidence were removed. Existing Git history was not rewritten. The deterministic all-follow reference remains unaffected.

| Retired condition | Job ID suffix | Execution commit |
| --- | --- | --- |
| Relay Simple | `a2a6160f17a0` | `1045f37a` |
| Native direct profit-sign Simple | `c1eb6c00bb6e` | `fb900058` |
| Native direct profit-sign Pi | `e98b62b8175b` | `274127ba` |
| Native direct profit-sign Codex | `3d2df39a411b` | `c3bb2a78` |
| Native direct P&L v2 Simple | `6fdf1958c944` | `69217e8` |
| Native direct P&L v3 Simple | `b37fef45ec4b` | `d84f812` |

Previous result-document commits: `e090378`, `a27688e`, `6e7231a`. Do not use these retired results as controls or pool them into subsequent dynamically bounded Modeling runs.

## Retired progressive-history v4 execution

The owner retired the completed Simple Agent dynamic v4 group on 2026-12-25
because the initial signal was missing direct token name/symbol metadata and
MCP was to be revised under the updated data standard before repeating the
experiment. Its job identifier was `2c182491977c` and execution source
`2aa8d21084a1d8d0d3016f5c4d9f5f3e185d54fc`. The published report and point,
and this group's independent private artifacts, were removed. Git history
was not rewritten; do not use this retired condition as a scored control.
