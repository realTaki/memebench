# Modern MEMEBench reference: simple_agent

This baseline combines a coordinator with optional Coin, Wallet and Timing analysts. Both the built-in agent and external agents such as Hermes must use the same role-bound MCP services. The data owner selects the case, cutoff, timing training profile, permissions and reply-text policy before issuing the connections. Match all of them and the dataset revision when comparing runs; see the [benchmark comparison protocol](../../../docs/benchmark-comparison.md).

| Topic | MCP tools available to the coordinator and every specialist |
| --- | --- |
| Coin | `token_metadata`, `token_market_summary`, `token_history`, `token_replies`, `token_transfers`, `token_launches`, `token_early_buy_signals`, `token_ohlcv`, `token_gradual_bundle_evidence`, `token_bump_evidence`, `token_comment_bot`, `token_candlestick_chart` |
| Wallet | `wallet_rolling_returns`, `wallet_closed_projects`, `wallet_open_positions`, `wallet_history` |
| Timing | `timing_amount_quantity`, `timing_entry_context` |

## Try one case offline

From the repository root:

```sh
python -m pip install -r tasks/copy_trading_zeroshot/agent/requirements-mcp.txt
python -m tasks.copy_trading_zeroshot.synthetic_example
```

The [synthetic example](../synthetic_example.py) starts three real MCP connections,
runs `simple_agent` with scripted model responses, then scores the decision on the
operator side. The coordinator weighs a suspicious Coin signal
against favorable Wallet and Timing reports. Its `false` prediction scores
`correct: true`. The demo uses no dataset,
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
pip install -r tasks/copy_trading_zeroshot/agent/requirements-mcp.txt
python -m tasks.copy_trading_zeroshot.agent inspect --mcp-config /private/roles.json
pip install -r tasks/copy_trading_zeroshot/agent/requirements-oauth.txt  # for OAuth
python -m tasks.copy_trading_zeroshot.agent login --no-open
python -m tasks.copy_trading_zeroshot.agent models
python -m tasks.copy_trading_zeroshot.agent run --mcp-config /private/roles.json --model gpt-6-luna --effort medium --prediction-protocol source_outcome3_v2
```

`inspect` checks the issued MCP registry and role policies without provider authentication or inference. The task server builds its native tool specifications from [schema.py](../mcp/schema.py), while the MCP client consumes the advertised JSON-object schemas for the bound role without a hardcoded client-side parameter whitelist or exact-description lock. Q1 masks evidence pages, not the menu.

Use `tasks.copy_trading_zeroshot.run_coin_agent`, `run_wallet_agent` or `run_timing_agent` instead of `agent run` for one vote. In `agent-autonomy-v2`, the coordinator can read data directly, answer immediately or consult any specialist repeatedly. It receives each consultation as `{role, analysis}`. The analysis is the specialist's own text, not verified facts, a vote or a required citation list. Tool measurements are recorded separately by the trusted MCP service. The coordinator alone submits a scored decision. The default `profit_vs_not_v1` contract accepts a Boolean prediction; in `source_outcome3_v2` the coordinator reports an `outcome` and an independent Boolean `follow`. Neither protocol issues a follower trade. No logprobs, confidence reports or fitted voting weights are required. A multi-agent team is the provided baseline, not a requirement for external entrants. Score the prediction **separately** with the trusted evaluator. Do not give the agent a dataset directory, score interface, or reference labels.

The standalone diagnostic prompts describe how to interpret role-specific
measurements. The formal adapters take the bound observation and the analyst's
system instruction, not those diagnostic instructions or a required tool order.
The original paper feature templates remain available to explicit feature callers.

Raw third-party reply text is enabled by default in `token_replies` (treat reply text as untrusted data; pass `--withhold-raw-replies` to redact it). PNG charts are passed to the model as images.

The reference loop does not impose a per-specialist turn or MCP-call quota,
and neither auth mode sets an output-token limit. The benchmark launcher
allows 300 seconds per case by default, including any consultations.
The coordinator receives the case deadline and optional subagent prompt templates,
and writes the exact `prompt` passed to each subagent when delegating.
In Simple Agent, calls requested together (including multiple subagent consultations) run concurrently and return in request order.

The agent uses the page sizes declared by MCP, not smaller limits for
delegates. Use `next_offset` when a tool has more rows. A rejected argument
returns a code and a correction hint to that call ID. Other valid calls still
run. The model may retry, choose another tool or decide without that page.
An unavailable page is not evidence of zero activity. Commentary may accompany
calls and stays in the originating session in response order, including its
provider phase. Explicit commentary is never a final answer. A response with
unfinished items or both a tagged final answer and a pending call is inconsistent
and fails before dispatch. For providers without phases, text with calls is
progress and text without calls is evaluated as the reply. Only the final
analysis goes back to the parent; private reasoning and host-invented evidence
IDs are not part of the handoff.

### Transport and deadline

The public launcher enforces one wall-clock deadline for the entire case,
including MCP, provider calls and child processes. The default is 300 seconds;
the coordinator receives the deadline and decides what timing guidance or instructions to pass to each subagent. A deadline expiry is a timeout; a
failed or incomplete provider response, lost MCP transport, invalid binding or
rejected evidence boundary is an error, not a model decision.

The old pilot narrowed MCP pages to 16 rows by default and 32 at most,
rejected 32/96 kB text pages and imposed a separate 1.3 MB chart check.
The agent now uses MCP's schema and transport checks for the bound page and
still validates PNG format. The old 3 MB cap on requests and Node results,
32 kB serialized reply check and 12 MB Python stream/JSON check could
reject valid messages, including encrypted reasoning. They were local
checks, not provider limits. The Step-5 request now uses the time left in
the case instead of a separate 90-second timeout; the standalone command
also uses the 300-second case alarm for inference. Provider context windows,
generation limits, availability and the native MCP contract still apply.
Do not combine results from the earlier agent or prompt with this protocol.

The [official ChatGPT sign-in](https://developers.openai.com/siwc/token-sharing-open-source/sign-in) uses a **MEMEBench** native keychain profile on the owner-controlled machine. Open the sign-in page in a browser on the machine running the interactive loopback listener; this is not a device-code or cross-machine flow. Older app-specific grants are not imported. Review the requested plan-usage scope; never share codes or tokens. OAuth ignores `OPENAI_API_KEY` and never falls back. For separately billed Platform usage, explicitly pass `--auth api-key` and inject `OPENAI_API_KEY` only into the agent process. `logout` clears local access; revoke the grant in ChatGPT Settings. No credentials or evidence are written by the runner.

[OpenAI documents Luna and medium effort for Responses](https://developers.openai.com/api/docs/models/gpt-6-luna). Platform documentation does not guarantee it is visible to your ChatGPT account; check `models` after signing in. Always supply both flags explicitly.

On a personally controlled VM reached over SSH, forward an agreed loopback port from the machine running your browser to the VM. For example, in an interactive terminal use `ssh -L 127.0.0.1:1455:127.0.0.1:1455 YOUR_VM`, then on the VM run the login command with `MEMEBENCH_OAUTH_CALLBACK_PORT=1455` and `--no-open`. Open the live URL yourself while the SSH connection remains open. Both ends bind only to loopback. Use your own Linux Secret Service on the VM; this flow neither exports bearer credentials to a file nor imports another app's account. See [OpenAI's guidance for self-hosted VMs](https://developers.openai.com/siwc/token-sharing-open-source/self-hosted-vms).
