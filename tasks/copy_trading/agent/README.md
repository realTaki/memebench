# Modern MEMEBench reference agent

This is the built-in baseline for people without an agent of their own. A Hermes, other agent harness, or hand-written adapter can enter separately. Keep the same dataset snapshot, issued sample selection, role evidence policy, and trusted evaluator; do not compare this baseline with different tool permissions, reply-text policy, timing thresholds, or case splits. This is the **modern MEMEBench** task, not CopyTrading paper reproduction and not a migration of its single-tool adapter. See the [benchmark comparison protocol](../../../docs/benchmark-comparison.md).

The base `CopyTrading` evaluator and registry are provider-independent. The reference agent uses only the existing tool names/schemas, binds them to the evaluator-issued observation, and freezes majority vote (2 of 3) as its **uncalibrated** fusion rule. `--score` invokes the existing `Evaluation.verify` locally after all three roles complete; labels, outcomes, and scorer results never enter model requests. The model cannot change the cutoff or sample. Indexing, pagination, and chart time windows are validated by the same bound tools as external runners. The role allowlists derive from the modern role guidance:

| Role | Canonical tools |
| --- | --- |
| Coin (10) | `token_history`, `token_replies`, `token_transfers`, `token_launches`, `token_early_buy_signals`, `token_ohlcv`, `token_gradual_bundle_evidence`, `token_bump_evidence`, `token_comment_bot`, `token_candlestick_chart` |
| Wallet (2) | `wallet_history`, `wallet_rolling_returns` |
| Timing (1) | `timing_amount_quantity` |

## Running the baseline and signing in

Use the canonical dataset and dependencies described in the [modern task](../README.md). The default selects **one** observed MEMEBench candidate with `seed=42`, `scope="all"`, `min_wallet_prior_tokens=16`. A different canonical release or seed can select a different candidate. No original-paper allowlist is required. This pilot has no large batch runner, benchmark claim or precomputed replay pretending to offer the indexed data tools. Tool results come from the local canonical snapshot.

```sh
python -m tasks.copy_trading.agent inspect --dataset .
```

`inspect` checks the actual registry against one deterministic sample without sending data, logging evidence, or making model calls. It uses PyArrow with one read/computation thread. Timing defaults to `train_thresholds_required` if amounts are available but a frozen threshold is not. To evaluate thresholds, supply `--timing-train-profile /private/frozen-train.json` on `inspect` and `run` with `amount_usd_q25`, `token_quantity_q25` and `training_revision`. The existing tool validates structure and values, not the profile's provenance. Prepare it only on a designated training split; never fit it during this pilot.

For OAuth, install the [shared requirements](../../copy_trading_original/agent/requirements-oauth.txt) into a private environment on your own machine with the canonical data:

```sh
python -m tasks.copy_trading.agent login --no-open
python -m tasks.copy_trading.agent models
python -m tasks.copy_trading.agent run --dataset . --model gpt-6.2-sol --effort high
```

Open the registration URL in your own browser on the same machine. The native keychain profile is **MEMEBench Modern Reference Agent**, separate from the original app's identity and credential store. A valid account must approve the actual ChatGPT-plan-use scope. The implementation uses official [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source/sign-in); keep credentials under your control, never copy them to the repository, Kaggle, or a shared service. `logout` clears locally stored access; remote revocation is in ChatGPT Settings. Without `--no-open`, the program opens your default browser. If the key has expired, reauthorize; this small pilot does not refresh in the background.

To run only one role, use its task-level launcher instead of `agent run`.
All three launchers share the **modern** credential profile and sample selection:

```sh
python -m tasks.copy_trading.run_coin_agent --dataset . --model gpt-6.2-sol --effort high
python -m tasks.copy_trading.run_wallet_agent --dataset . --model gpt-6.2-sol --effort high
python -m tasks.copy_trading.run_timing_agent --dataset . --model gpt-6.2-sol --effort high
```

A launcher runs its own bounded tool loop and reports that role's vote only. It
does not run the other roles, fuse their votes, or offer `--score`.

Choose an explicit eligible model and effort. OAuth defaults on, ignores `OPENAI_API_KEY`, and never falls back. To opt into separately billed Platform API usage, explicitly append `--auth api-key` with `OPENAI_API_KEY` injected into your process environment. No saves, retry, background work or live inference occurs when installing or inspecting. Live requests are streaming, `store:false`, on the official Responses endpoint. No raw prompts/evidence, credentials, reply text, model prose or streams are logged. The app's bounded run permits at most **14 requests** and **20 local tool calls** in total (Coin 6/12, Wallet 5/6, Timing 3/2); API Key mode caps each request at 4,096 generated tokens, OAuth preview supports only the local request/item/byte limits, not an upstream token cap. Tool and request limits are not a latency guarantee; first reads, especially wallet history-derived returns, can be slow on a cold snapshot. An oversized page requests a smaller page rather than silently truncating it. Wallet, Timing and Coin responses remain independent.

## Use an external agent on the same policy

Use the exported binder on the `tools` passed to your native adapter. The binder does not require OpenAI, OAuth, or any model dependency:

```python
from tasks.copy_trading import CopyTrading
from tasks.copy_trading.agent import bind_role_tools

task = CopyTrading.from_dataset(".")
sample, = task.sample(1, seed=42, scope="all", min_wallet_prior_tokens=16)

def run_role(role, harness):
    def model(*, system, user, tools):
        tools = bind_role_tools(role, tools) # exactly the baseline's evidence boundary
        return harness.answer(system=system, user=user, schemas=tools.tool_schemas, dispatch=tools)
    return task.run_with_tool(model, sample, role=role)
```

The binder provides the exact native schemas and server-side role filtering. For unaffiliated content, the shared default leaves `token_replies` available, preserves its pagination, timestamps and author metadata, and returns `text:null` with `text_withheld:true` instead of third-party raw text. `token_comment_bot` still uses all eligible prior labels for aggregate counts. Use `allow_reply_text=True` only alongside the baseline's explicit `--allow-raw-replies` comparison setting and with authorization to send the text. Keep the default reply projection and report it for reproducibility. Tool outputs and first-buy observations contain only model-facing evidence. The baseline turns PNG data URLs into image parts; external adapters can do the same. The generic trusted `task.for_sample(sample)` remains unfiltered for existing library clients; using it directly does not reproduce this baseline's role/privacy boundary. For a controlled comparison, also match the same fixed majority rule, budget, and one case. Model-specific transport is replaceable.
