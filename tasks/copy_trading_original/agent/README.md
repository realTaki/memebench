# MEMEBench Original mode (one-decision pilot)

A local MEMEBench reproduction mode, not an Apps SDK connector, Codex credential importer, trading bot or batch service. No transactions. Each role sees one namespaced zero-argument function. Each is a model-facing alias for an actual MCP call to the same original tool on a different single-role connection for the issued decision:

| Role | Function under the `memebench` namespace | Original call bound by the application |
| --- | --- | --- |
| Coin | `original_coin()` | `copytrading_original(bot="coin_bot")`: 5 fields and optional PNG |
| Wallet | `original_wallet()` | `copytrading_original(bot="wallet_bot")`: 9 fields |
| Timing | `original_timing()` | `copytrading_original(bot="timing_bot")`: 3 fields |

All field values are local point-in-time reconstructions, not proof of original historic input equality. The application uses the original task’s role prompts/templates, includes the published demonstrations by default, and validates the original Boolean decision and reasoning keys. It prints only role votes, not model prose. No role sees another role's input, decision, or tool. No ensemble rule, labels, metrics, credential files or datasets are bundled.

## Published few-shot demonstrations

The application defaults to **two demos per role**, a positive and a negative,
each with the upstream user turn and assistant JSON reply in their original
order. These are the published `COT_COIN_AGENT`, `COT_WALLET_AGENT`, and
`COT_TIMING_AGENT` messages materialized from
[pinned `scripts/prompt.py`](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/scripts/prompt.py),
not the later C1 synthetic examples. The Coin demo comments and both charts
come from [the author's pinned asset tree](https://github.com/lyc0603/meme/tree/3c899a1fdc991d92986b6fb8cfd6039e4d2ca810/figures).
The app does not download charts. It submits their commit-pinned public
URLs with the original high-detail setting, so live Coin inference needs a
model and provider that can render those two public images. The current
case's separate Coin chart, if any, still comes from the local tool.

These fixed demonstration replies are not the reviewed case's target labels.
Each role sees only its own demonstrations and tool. For blind evaluation,
exclude any case that overlaps these demonstrations during review. If overlap
cannot be ruled out, do not count that case as a blind result. The default
raw-comment restriction still applies to the evaluated fixture; the public
demo excerpts are fixed.

This preserves the published demo content, not the full historical system:
the paper batched GPT-4o Chat Completions and put the case features directly
in the user message; this app uses Responses with explicitly selected models
and a role-scoped tool call. The modern agent is unaffected.

## Offline workflow

From the repository root, Python 3.11+. OAuth requires `pip install -r tasks/copy_trading_original/agent/requirements-oauth.txt` in a private virtualenv. Offline dataset preparation additionally needs the same PyArrow/index/chart dependencies as the existing original task. Only the data owner prepares and reviews fixtures. The trusted MCP servers read the fixture and manifest; mount neither in the live agent.

```sh
python -m tasks.copy_trading_original.agent prepare --dataset /path/to/canonical/root --seed 42 --output /private/path/case.json
```

Preparation picks exactly **one candidate** from the current canonical `scope="paper"` (token membership), `wallet_prior_tokens >= 16`. On the audited snapshot the full task has 34,012,961 rows; token membership covers 2,042,878; that additional filter leaves 1,324,370. These are **not** counts of verified original-paper test rows. The selector may read narrow eligibility columns across row groups, so run preparation once on the data owner machine, not for every model/role. It creates a new owner-only fixture, rejects raw comments by default, and prints the fixture digest. The fixture contains only allowlisted role fields, Coin chart if available, seed, format and a local match hash. No sample ID, wallet address, token address, label or target score is explicitly exported. Nonempty third-party comment text can itself contain identifiers; preparation, the trusted server and the client must each opt in to use it (client flag: `--allow-raw-comments`). Model output is not used as a tool parameter. Never publish the fixture without release review.

**Live evaluations require independent author-row reconciliation.** A trusted evaluator checks the original row, eligibility, split and applicable label definition against pinned upstream evidence, not just the canonical token membership flag. It generates a reviewed manifest **separately** and binds the approved row and feature snapshot. Do not manufacture a manifest from a candidate just to bypass the review. The precomputation pipeline can generate the small fixture/manifest once and reuse it across permitted local tests; only the trusted reviewer supplies the manifest. The program does not claim a cryptographic proof of the reviewer's research and does not score predictions.

```json
{"format":"reviewed-original-paper-v2","source_reference":"<independent pinned source and verified split>","samples":{"<sha256 of ASCII sample_id>":{"fixture_sha256":"<fixture sha256>","paper_split":"test"}}}
```

This is a **bounded pilot**, not a million-case manifest loader. The reviewed split must match the selected split (default: `test`). Supply a reviewed one-case manifest/shard (4 MB maximum). Fixture digest: SHA256 of UTF-8 Python `json.dumps(fixture,sort_keys=True,separators=(",",":"),allow_nan=False)`. The trusted server verifies the reviewed fixture and manifest before exposing evidence. The client checks the issued role bindings, the MCP tool registry and the shape of tool results. No paper manifest or live authorization is included.

## Owner-controlled authentication

Only use the OAuth path for your own work in a local, user-controlled application. Do not deploy shared sign-in or sync a credential store to a cloud service, Kaggle, a teammate or this repository. The eligible personal/local project path is described in the [official Cookbook](https://developers.openai.com/cookbook/articles/sign-in-with-chatgpt). Account/workspace availability and actual consent are checked at runtime, not presumed. [SIWC Terms](https://openai.com/policies/sign-in-with-chatgpt-terms/).

On the machine where the user controls the local browser and native keychain:

```sh
python -m tasks.copy_trading_original.agent login --no-open  # manual loopback sign-in; use your own browser on this machine
python -m tasks.copy_trading_original.agent models          # discovery only, does not run inference
```

Open the displayed authorization URL on this device, choose the intended account/workspace, and review ChatGPT plan usage for **MEMEBench**. Modern and Original use one registration in the native keychain on the same owner-controlled machine, so sign in once from either task mode. Older app-specific grants are not imported. Never share the URL or paste codes/passwords into chat. Without `--no-open`, the interactive CLI requests the OS default browser. The OAuth listener binds only to 127.0.0.1; open the browser on that same machine. There is no device-code or cross-machine flow. It checks state, PKCE exchange, issued client ID, JWKS signature, issuer, audience, expiry, nonce and returning identity before accepting the **token-response** `chatgpt.tokens.use.direct` grant. A successful sign-in without the scope cannot run inference. Use `login --no-open --reconsent` to explicitly review the grant.

Only macOS Keychain or Linux Secret Service can hold credentials, no plaintext fallback. One owner, one registration/workspace per local keychain app profile, no concurrent sign-ins. The app persists only registration/subject, host ID and a short-lived access token/expiry/scopes. It discards refresh/ID tokens; reauthorize on expiry. `logout` removes local access for both modes (and preserves the registration); revoke the app in ChatGPT Settings to remove its remote permission. This application independently implements the [official direct public-client flow](https://developers.openai.com/siwc/token-sharing-open-source/sign-in); it does not modify or copy the DevKit.

## Running a reviewed pilot

The operator supplies a read-only roles config. Each entry targets a preprovisioned, role-specific stdio bridge to a separately isolated trusted MCP server; for example:

```json
{"roles":{
 "coin":{"transport":"stdio","command":"/opt/bridges/original-coin","args":[]},
 "wallet":{"transport":"stdio","command":"/opt/bridges/original-wallet","args":[]},
 "timing":{"transport":"stdio","command":"/opt/bridges/original-timing","args":[]}
}}
```

All three servers must present one matching, opaque supervisor-issued run binding (not a sample identifier) for a combined run. The client reads each server's observation and calls `copytrading_original` over MCP for evidence. Do not mount server code, data, manifest, labels, credentials or a privileged container socket into a model-controlled workspace. Only an operator may run `prepare`, select the paper split or score results. The bundled server offers stdio only. An already isolated Streamable HTTP relay can be used at a literal loopback IP:port/mcp via `{"transport":"streamable-http","url":"http://127.0.0.1:49001/mcp"}`.

Select an explicit model returned by the signed-in account's `models` command. [The Platform API documents GPT-6 Luna with medium effort](https://developers.openai.com/api/docs/models/gpt-6-luna); its presence on the Platform does not guarantee OAuth availability. The app also allows GPT-6.2 Sol/Astra with high/xhigh/max/ultra. Always supply the model and effort explicitly. No retries, fallback, inferred model or automatic spending. Example only, not a claim of live testing:

```sh
pip install -r tasks/copy_trading_original/agent/requirements-mcp.txt
python -m tasks.copy_trading_original.agent run --mcp-config /private/roles.json --model gpt-6-luna --effort medium
```

For one role only, use the matching task-level launcher with its role-bound MCP connection. For example:

```sh
python -m tasks.copy_trading_original.run_coin_agent --mcp-config /private/roles.json --model gpt-6-luna --effort medium
```

The other launchers are `tasks.copy_trading_original.run_wallet_agent` and
`tasks.copy_trading_original.run_timing_agent`. Each uses the shared MEMEBench
OAuth profile and the original evidence gate, makes at most two requests, and emits only
that role's vote without fusion or scoring.

**Separate paid API path:** only if explicitly intended, set `OPENAI_API_KEY` using your own shell's secret injection and append `--auth api-key` to that run. It ignores OAuth and never saves the key. Default OAuth ignores environment API keys even on refusal, expiry or throttling. Both send only to the official Responses endpoint (redirects disabled); exactly one case, independently up to two requests per role, up to six calls, no retry and no background activity. Calls consume quota; there is no promise about per-call token count or dollar cost. HTTPS streams must complete, with `store:false`, no hosted tools and no previous-response ID. Only the selected role's 0-argument tool, allowlisted fields and optional chart are available. The second turn replays the role's own context, never evaluator-only labels. No raw requests, SSE, model reasoning or evidence are logged. [Official inference](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference), [preview limits](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations).
