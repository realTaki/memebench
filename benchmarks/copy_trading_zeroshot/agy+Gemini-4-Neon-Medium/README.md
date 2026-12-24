# AGY + Gemini 4 Neon Medium

This arm runs one unmodified Antigravity CLI agent per case. The agent sees
the Coin, Wallet and Timing tools for the same bound sample, not three
independent specialist conversations. It can use any subset of the 18 tools
or decide from the observation alone. A rejected tool call does not override
a later valid answer. The CLI sees the shared case deadline, including setup.
The final answer must still provide one Boolean `follow`. This experimental
arm is separate from the 15 ranked configurations.
The original seeded queue and the evaluator's outcome/economic rules are
unchanged. Auth mode is explicit and reported separately; neither mode falls back to the other.

## Prepare or preview

Install the official [Antigravity CLI](https://antigravity.google/docs/cli/reference/)
and the Copy Trading Python dependencies. The implementation was developed
against the documented 1.5.25 interface. The live tool inventory and billing
route require a small approved canary before a bulk run.

```sh
arm=benchmarks/copy_trading_zeroshot/agy+Gemini-4-Neon-Medium/run.sh
"$arm" --dataset /path/to/pinned/dataset --seed 42 --count 500 --offset 0 --stop-offset 5 --preview
```

Preview is the default. It only reads the paper-sample queue and does not
invoke AGY or need an API key.

## API run (only after budget approval)

Run in an isolated workspace with the official CLI and provide
`GEMINI_API_KEY` via the operator's secret store. In Kaggle, create a secret
with this name and attach it to the notebook (never put it in a notebook cell,
output, metadata or repository). To enable a bounded paid run, use
`--auth api_key --run-approved` in place of `--preview` and keep the explicit
`--stop-offset`. This switch is not a dollar cap.

In a Kaggle notebook, wire the secret to only the paid child process. Keep
the private ledger out of `/kaggle/working` and keep Internet off until a
model run has been approved:

```python
# Example for a later, approved five-case run. Do not print env or the secret.
import os
from pathlib import Path
import subprocess
from kaggle_secrets import UserSecretsClient

arm = Path("benchmarks/copy_trading_zeroshot/agy+Gemini-4-Neon-Medium/run.sh")
dataset = "/kaggle/input/your-pinned-authorized-memebench-dataset"
env = dict(os.environ, GEMINI_API_KEY=UserSecretsClient().get_secret("GEMINI_API_KEY"))
with open("/tmp/memebench-private-decisions.jsonl", "x", opener=lambda p, f: os.open(p, f, 0o600)) as ledger:
    subprocess.run(
        [str(arm), "--dataset", dataset, "--count", "500", "--seed", "42",
         "--offset", "0", "--stop-offset", "5", "--auth", "api_key", "--run-approved"],
        env=env, stdout=ledger, check=True,
    )
```

## Subscription login (optional)

For a contributor who chooses subscription quota, use the official Google
login separately under a dedicated, private AGY Home. No API secret is read
in this mode. Use `--auth subscription_oauth --subscription-home /path/to/private/home`
with the same explicit run-gate and queue bounds. Doing the official one-time
interactive login on a terminal may be more convenient than in Kaggle. The
launcher rejects inherited customizations and disables credit overages. It
does not copy login credentials between profiles or fall back to billing.

## Isolation and session history

API mode uses a new Home and a local session per case; the CLI never creates a
Google-account session in that mode. Subscription mode keeps the official
login in the dedicated Home and does not start remote sessions. AGY does not
document an equivalent to Codex's ephemeral flag. Do not assume local artifact
cleanup or an isolated Home disables provider logging or account-level
telemetry. Google keeps the telemetry preference on the account; contributors
can turn it off in the official settings. The harness leaves the account
setting unchanged.

The file tools available to the model are confined to `scratch/`. The
browser, web search, shell and personal extensions are excluded; stand-alone
shell access would require a separately validated containment layer. Only
eager, local role-bound MCP servers are enrolled. The hook blocks other
tools, and the adapter rejects unexpected inventory and tool events. Before
approving real Kaggle runs, verify the negative controls and evaluator/MCP
boundary there; a clean Home by itself is not OS containment. The JSONL from
the launcher is a private operational ledger.

## Contribute an aggregate

After the dataset version and arm are available to contributors, use a
versioned Kaggle notebook: pin the dataset release, MEMEBench commit, AGY
version, model and effort; keep the same seed and paper filter. Use your
own API project. Export only the evaluator's aggregate `results.json`,
with investment, P&L and ROI. Link the exact completed notebook version
that produced the artifact in your pull request. The reviewer should be
able to fetch that version's output and match the submitted file.
Keep keys, raw conversations, per-case ledgers and usage out of both the
public notebook outputs and Git. See the repository contribution guide.
