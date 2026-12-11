# Modern MEMEBench reference: simple_agent

Use this three-role baseline when you do not bring your own agent. Both the built-in agent and external agents such as Hermes must use the same role-bound MCP services. The data owner selects the case, cutoff, timing training profile, permissions and reply-text policy before issuing the connections. Match all of them and the dataset revision when comparing runs; see the [benchmark comparison protocol](../../../docs/benchmark-comparison.md).

| Role | MCP tools |
| --- | --- |
| Coin (12) | `token_metadata`, `token_market_summary`, `token_history`, `token_replies`, `token_transfers`, `token_launches`, `token_early_buy_signals`, `token_ohlcv`, `token_gradual_bundle_evidence`, `token_bump_evidence`, `token_comment_bot`, `token_candlestick_chart` |
| Wallet (4) | `wallet_rolling_returns`, `wallet_closed_projects`, `wallet_open_positions`, `wallet_history` |
| Timing (2) | `timing_amount_quantity`, `timing_entry_context` |

## Try one case offline

From the repository root:

```sh
python -m pip install -r tasks/copy_trading/agent/requirements-mcp.txt
python -m tasks.copy_trading.synthetic_example
```

The [synthetic example](../synthetic_example.py) starts three real MCP connections,
runs `simple_agent` with scripted model responses, then scores the decision on the
operator side. The Coin judgment is `false`, Wallet and Timing are `true`, and the
parent's `false` prediction scores `correct: true`. The demo uses no dataset,
credentials or model calls. This is a wiring demonstration, not a benchmark score.

## Connect one case

The operator runs one trusted MCP server per role and supplies a small **read-only config** in the agent environment. For example, these absolute executable paths denote *preprovisioned relays*, each wired to the right server, not dataset readers or generic shell services:

```json
{"roles":{
  "coin":{"transport":"stdio","command":"/opt/bridges/coin","args":[]},
  "wallet":{"transport":"stdio","command":"/opt/bridges/wallet","args":[]},
  "timing":{"transport":"stdio","command":"/opt/bridges/timing","args":[]}
}}
```

Use OS/container isolation: mount no dataset, labels, server source, supervisor credentials, or privileged container-control socket into the agent. MCP is not by itself a sandbox. A three-role run checks a single matching, opaque supervisor-issued run binding before inference. The agent never receives a case ID or requests a case by ID. If you already operate a private tunnel/relay for Streamable HTTP, a client entry can instead be `{"transport":"streamable-http","url":"http://127.0.0.1:49001/mcp"}` in an isolated network namespace. The bundled server implements stdio; no listening server, tunnel or port is provisioned by this client.

```sh
pip install -r tasks/copy_trading/agent/requirements-mcp.txt
python -m tasks.copy_trading.agent inspect --mcp-config /private/roles.json
pip install -r tasks/copy_trading/agent/requirements-oauth.txt  # for OAuth
python -m tasks.copy_trading.agent login --no-open
python -m tasks.copy_trading.agent models
python -m tasks.copy_trading.agent run --mcp-config /private/roles.json --model gpt-6-luna --effort medium --prediction-protocol source_outcome3_v2
```

`inspect` checks the issued MCP registry and role policies without provider authentication or inference. Use `tasks.copy_trading.run_coin_agent`, `run_wallet_agent` or `run_timing_agent` instead of `agent run` for one vote. In a full run, the parent delegates once to each specialist. Each specialist uses only its own MCP tools and returns its forecast plus one to three citations to measured facts. The parent sees those judgments and citations, not the child transcripts, raw comments or dataset. In `source_outcome3_v2` the parent reports an `outcome` of `profit`, `loss`, or `break_even`, and a separate Boolean `follow` under `fixed_usd_source_return_v1`, with its three forecasts under `role_outcomes`. The parent outcome is scored even when it disagrees with the majority. Omit the protocol flag to use the historical `profit_vs_not_v1` Boolean contract and its `prediction`/ `role_votes` report. Neither protocol issues a follower trade. No logprobs, confidence reports or fitted voting weights are required. A multi-agent team is the provided baseline, not a requirement for external entrants. Score the prediction **separately** with the trusted evaluator. Do not give the agent a dataset directory, score interface, or reference labels.

Raw third-party reply text is withheld by default. A server permitted to return it also requires an explicit client `--allow-raw-replies`; obtain permission first and report the policy. PNG charts are passed to the model as images. Bounds per role (requests/MCP calls): Coin 7/14, Wallet 6/8, Timing 4/4. The parent adds two to four model requests: up to three delegation rounds and one final decision. Multiple delegations in one round are dispatched sequentially in request order. API-key mode caps each request at 4,096 generated tokens. OAuth has local request, item and byte bounds but no upstream token cap. No retries or batch scheduling.

The [official ChatGPT sign-in](https://developers.openai.com/siwc/token-sharing-open-source/sign-in) uses one **MEMEBench** native keychain profile for both Modern and Original on the same owner-controlled machine. Run `login` from either mode, not both. Open the sign-in page in a browser on the machine running the interactive loopback listener; this is not a device-code or cross-machine flow. Older app-specific grants are not imported. Review the requested plan-usage scope; never share codes or tokens. OAuth ignores `OPENAI_API_KEY` and never falls back. For separately billed Platform usage, explicitly pass `--auth api-key` and inject `OPENAI_API_KEY` only into the agent process. `logout` clears local access for both modes; revoke the grant in ChatGPT Settings. No credentials or evidence are written by the runner.

[OpenAI documents Luna and medium effort for Responses](https://developers.openai.com/api/docs/models/gpt-6-luna). Platform documentation does not guarantee it is visible to your ChatGPT account; check `models` after signing in. Always supply both flags explicitly.

On a personally controlled VM reached over SSH, forward an agreed loopback port from the machine running your browser to the VM. For example, in an interactive terminal use `ssh -L 127.0.0.1:1455:127.0.0.1:1455 YOUR_VM`, then on the VM run the login command with `MEMEBENCH_OAUTH_CALLBACK_PORT=1455` and `--no-open`. Open the live URL yourself while the SSH connection remains open. Both ends bind only to loopback. Use your own Linux Secret Service on the VM; this flow neither exports bearer credentials to a file nor imports another app's account. See [OpenAI's guidance for self-hosted VMs](https://developers.openai.com/siwc/token-sharing-open-source/self-hosted-vms).
