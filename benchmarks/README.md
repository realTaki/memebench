# Copy Trading benchmarks

**Tasks:** ZeroShot’s model/harness runs and published ranking are below; [Modeling entries and results](copy_trading_modeling/README.md) are separate. Both have [local Harbor entry points](../tasks/_harbor/README.md).

## Official ranking and reproduction

The [leaderboard](https://realtaki.github.io/memebench/#current-ranking) displays the
24 current native Harbor groups: twelve ZeroShot seed-42/200 and twelve Modeling
seed-42/500. The all-follow references and optional common-tail sensitivity are
displayed separately; official scores are unmodified. Each current report pins its
actual source commit, data version, prompt, decision and evaluator receipts. To
reproduce the procedure, make a normal full clone and check out the exact execution
revision from the report; then use its documented native entry and authorized
dataset releases. Previous files remain available in [Git history](https://github.com/realTaki/memebench/tree/9f234d902198f9f4e53b69004984886801870469/benchmarks).

## Run a configuration
Current verified entries use [native Harbor](../tasks/_harbor/README.md) only. The four GPT Medium model profiles (Luna, Terra, Sol, Astra) each have Simple, Pi and Codex SDK entries for both ZeroShot and Modeling, 24 native configurations. Profiles use the same checked task entry, not copied historical runners. The benchmark starts the real model/Harness inside the disposable Agent container, using the declared native runtime login. No custom provider proxy or old standalone runner.

```sh
arm=benchmarks/copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium
"$arm/run.sh" --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200 --dry-run
"$arm/run.sh" --shared /path/to/shared --examples /path/to/examples --seed 42 --size 200
```

See Harbor documentation for resource, prompt and timing conditions, private run evidence and resume. The dry run makes no model request. Provider login, live quota and actual execution must be checked separately. The current GPT native profiles use the existing ChatGPT subscription route. GPT-6.3 Astra is available in the account catalog at 272,000 tokens; the older pinned Pi SDK provides its Codex Responses transport descriptor, but the actual outgoing model ID remains gpt-6.3-astra. Native Pi/Codex defaults are preserved. A no-model dry run does not establish live model access or quota.

Only the current native entries are runnable from main; use the exact pinned execution revision for a previously published result.

### Current native matrix

All 24 GPT mainline groups are complete and verified on the current task-specific
cohorts. Read the [ZeroShot200 reports](copy_trading_zeroshot/) and
[Modeling500 reports](copy_trading_modeling/README.md) for exact execution conditions.
Modeling uses official task examples V2; ZeroShot uses task examples V1. Both use
shared V1. The two server-owned roster admissions were qualified independently at
[eb9d40b](https://github.com/realTaki/memebench/commit/eb9d40ba230a145dbc68583b16a49c53f34d23f5).
For a new run always perform the documented native dry-run and admission first.

### Step-5 Medium native Harbor profiles (offline only)

| Harness | ZeroShot | Modeling | Native transport |
|---|---|---|---|
| Simple | [profile](copy_trading_zeroshot/simple-agent+Step-5-Medium/config.json) | [profile](copy_trading_modeling/simple-agent+Step-5-Medium/config.json) | Native Responses SDK |
| Pi | [profile](copy_trading_zeroshot/pi-agent-session+Step-5-Medium/config.json) | [profile](copy_trading_modeling/pi-agent-session+Step-5-Medium/config.json) | Native Responses model registration |
| Codex SDK | [profile](copy_trading_zeroshot/codex-sdk+Step-5-Medium/config.json) | [profile](copy_trading_modeling/codex-sdk+Step-5-Medium/config.json) | Native Codex custom Responses provider |

The current configurations use the previously designated sponsor's direct Responses-compatible gateway, `https://co.air-outer.com/v1`, not a locally hosted forwarding API. All request exact `step-5`, Medium, and explicit `api_key` authentication. The configured 256,000-token context is carried forward from the earlier tested Pi configuration, not a claim of a verified new gateway context size.

No current key is available and **no real request has been made**. The owner will decide whether to obtain a replacement key later. For a future explicitly authorized run, the trusted operator places the replacement key in `~/.config/memebench/step5.json` as a private mode-0600 JSON file with `api_key` field; do not set the key in a profile, dataset, image build or result. The existing runtime credential mount supplies it to the native Agent. The gateway can be configured in the individual profile with the matching declared HTTPS host; no automatic provider substitution is used. Actual model admission requires a valid key and qualification. The provider's actual returned model identity, tool/wire compatibility, remaining quota and context must be verified when run authorization and a valid key exist. If a real provider does not report model identity for Simple/Pi, that run cannot be misrepresented as having verified it. For Codex, the native requested-model evidence is retained independently of any provider-reported model.

These configurations do not assume StepFun's separate Step Plan or ordinary paid API entitlements, and never fall back to another provider or model.
