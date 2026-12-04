# MEMEBench Paper Agent (one-decision pilot)

An independent local application, not an Apps SDK connector, Codex credential importer, trading bot or batch service. No transactions. Each role sees one namespaced zero-argument function. During offline preparation those three functions are bound in turn to the existing original tool for one issued decision:

| Role | Function under the `memebench` namespace | Original call bound by the application |
| --- | --- | --- |
| Coin | `original_coin()` | `copytrading_original(bot="coin_bot")`: 5 fields and optional PNG |
| Wallet | `original_wallet()` | `copytrading_original(bot="wallet_bot")`: 9 fields |
| Timing | `original_timing()` | `copytrading_original(bot="timing_bot")`: 3 fields |

All field values are local point-in-time reconstructions, not proof of original historic input equality. The application uses the shared paper role prompts/templates and validates the original Boolean decision and reasoning keys. It prints only role votes, not model prose. No role sees another role's input, decision, or tool. No ensemble rule, labels, metrics, credential files or datasets are bundled.

## Offline workflow

From the repository root, Python 3.11+. OAuth requires `pip install -r tasks/copy_trading_original/agent/requirements-oauth.txt` in a private virtualenv. Offline dataset preparation additionally needs the same PyArrow/index/chart dependencies as the existing original task. The live runner reads the prepared case without PyArrow or the raw dataset.

```sh
python -m tasks.copy_trading_original.agent prepare --dataset /path/to/canonical/root --seed 42 --output /private/path/case.json
```

Preparation picks exactly **one candidate** from the current canonical `scope="paper"` (token membership), `wallet_prior_tokens >= 16`. On the audited snapshot the full task has 34,012,961 rows; token membership covers 2,042,878; that additional filter leaves 1,324,370. These are **not** counts of verified original-paper test rows. The selector may read narrow eligibility columns across row groups, so run preparation once on the data owner machine, not for every model/role. It creates a new owner-only fixture, rejects raw comments by default, and prints the fixture digest. The fixture contains only allowlisted role fields, Coin chart if available, seed, format and a local match hash. No sample ID, wallet address, token address, label or target score is explicitly exported. Nonempty third-party comment text can itself contain identifiers; both prepare and run require an explicit `--allow-raw-comments` to use it. Model output is not used as a tool parameter. Never publish the fixture without release review.

**Live evaluations require independent author-row reconciliation.** A trusted evaluator checks the original row, eligibility, split and applicable label definition against pinned upstream evidence, not just the canonical token membership flag. It generates a reviewed manifest **separately** and binds the approved row and feature snapshot. Do not manufacture a manifest from a candidate just to bypass the review. The precomputation pipeline can generate the small fixture/manifest once and reuse it across permitted local tests; only the trusted reviewer supplies the manifest. The program does not claim a cryptographic proof of the reviewer's research and does not score predictions.

```json
{"format":"reviewed-original-paper-v2","source_reference":"<independent pinned source and verified split>","samples":{"<sha256 of ASCII sample_id>":{"fixture_sha256":"<fixture sha256>","paper_split":"test"}}}
```

This is a **bounded pilot**, not a million-case manifest loader. The reviewed split must match the selected split (default: `test`). Supply a reviewed one-case manifest/shard (4 MB maximum). Fixture digest: SHA256 of UTF-8 Python `json.dumps(fixture,sort_keys=True,separators=(",",":"),allow_nan=False)`. The live program refuses unknown metadata, out-of-schema role fields, nonnumeric wallet/timing facts and foreign tool requests. Every role's data and the manifest are checked before any inference. No paper manifest or live authorization is included.

## Owner-controlled authentication

Only use the OAuth path for your own work in a local, user-controlled application. Do not deploy shared sign-in or sync a credential store to a cloud service, Kaggle, a teammate or this repository. The eligible personal/local project path is described in the [official Cookbook](https://developers.openai.com/cookbook/articles/sign-in-with-chatgpt). Account/workspace availability and actual consent are checked at runtime, not presumed. [SIWC Terms](https://openai.com/policies/sign-in-with-chatgpt-terms/).

On the machine where the user controls the local browser and native keychain:

```sh
python -m tasks.copy_trading_original.agent login --no-open  # manual loopback sign-in; use your own browser on this machine
python -m tasks.copy_trading_original.agent models          # discovery only, does not run inference
```

Open the displayed authorization URL on this device, choose the intended account/workspace, and review ChatGPT plan usage for **MEMEBench Paper Agent**. Never share the URL or paste codes/passwords into chat. Without `--no-open`, the interactive CLI requests the OS default browser. The OAuth listener binds only to 127.0.0.1. It checks state, PKCE exchange, issued client ID, JWKS signature, issuer, audience, expiry, nonce and returning identity before accepting the **token-response** `chatgpt.tokens.use.direct` grant. A successful sign-in without the scope cannot run inference. Use `login --no-open --reconsent` to explicitly review the grant.

Only macOS Keychain or Linux Secret Service can hold credentials, no plaintext fallback. One owner, one registration/workspace per local keychain app profile, no concurrent sign-ins. The app persists only registration/subject, host ID and a short-lived access token/expiry/scopes. It discards refresh/ID tokens; reauthorize on expiry. `logout` removes local access (and preserves the registration); revoke the app in ChatGPT Settings to remove its remote permission. This application independently implements the [official direct public-client flow](https://developers.openai.com/siwc/token-sharing-open-source/sign-in); it does not modify or copy the DevKit.

## Running a reviewed pilot

Select an explicit model returned by the account catalog; the policy allowlist is GPT-6.2 Sol/Astra and explicit high/xhigh/max/ultra effort. No retries, fallback, inferred model or automatic spending. Example only, not a claim of live testing:

```sh
python -m tasks.copy_trading_original.agent run --fixture /private/path/case.json --reviewed-manifest /private/path/manifest.json --model gpt-6.2-sol --effort high
```

For one role only, use the matching task-level launcher with the same reviewed
fixture, manifest and split arguments. For example:

```sh
python -m tasks.copy_trading_original.run_coin_agent --fixture /private/path/case.json --reviewed-manifest /private/path/manifest.json --model gpt-6.2-sol --effort high
```

The other launchers are `tasks.copy_trading_original.run_wallet_agent` and
`tasks.copy_trading_original.run_timing_agent`. Each uses the original app's
OAuth profile and evidence gate, makes at most two requests, and emits only
that role's vote without fusion or scoring.

**Separate paid API path:** only if explicitly intended, set `OPENAI_API_KEY` using your own shell's secret injection and append `--auth api-key` to that run. It ignores OAuth and never saves the key. Default OAuth ignores environment API keys even on refusal, expiry or throttling. Both send only to the official Responses endpoint (redirects disabled); exactly one case, independently up to two requests per role, up to six calls, no retry and no background activity. Calls consume quota; there is no promise about per-call token count or dollar cost. HTTPS streams must complete, with `store:false`, no hosted tools and no previous-response ID. Only the selected role's 0-argument tool, allowlisted fields and optional chart are available. The second turn replays the role's own context, never evaluator-only labels. No raw requests, SSE, model reasoning or evidence are logged. [Official inference](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference), [preview limits](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations).
