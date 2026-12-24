# Step-5 API setup (Simple, Pi and Codex SDK)

The three Step-5 benchmark arms share only their local provider setup in
[`../_shared/step5/`](../_shared/step5/); the task contains no Step-5
provider implementation or required credentials. Other benchmark authors
provide their own model transport against the same task contract.

All three Step-5 arms already read their provider credentials from the environment:

| Variable | Value |
| --- | --- |
| `STEP5_API_KEY` | Your StepFun or sponsor-issued key |
| `STEP5_BASE_URL` | The issuer's HTTPS **Responses base URL**, including its API version path where required; omit the final `/responses` endpoint |
| `STEP5_MODEL` | `step-5` (pinned by these arms) |

Use the endpoint supplied with your key. These variables apply to the Step-5
arms; the GPT arms keep their existing Codex OAuth setup. Before opening the
sample queue, each Step-5 launcher checks all three variables locally and gives
a setup error with variable names only. `--help` and `--preview` work without
credentials. A successful setup check validates configuration syntax, not API
availability or remaining credit.

## Kaggle Secrets

Create and enable a Kaggle Secret named `STEP5_API_KEY`. Secrets are retrieved
with `UserSecretsClient`; they are not automatically environment variables.
Pass the retrieved key only in the benchmark child's environment. Install the
repository's Python/Node dependencies and attach both pinned datasets from the [Kaggle Kit](../../../kaggle-kit/) first.

```python
import os
import subprocess
from kaggle_secrets import UserSecretsClient

repo = "/kaggle/working/memebench"
arm = "simple-agent+Step-5-Medium"
# Alternatively: pi-agent-session+Step-5-Medium or codex-sdk+Step-5-Medium.
command = [
    f"{repo}/benchmarks/copy_trading_zeroshot/{arm}/run.sh",
    "--dataset", "/kaggle/input/datasets/takiwang/memebench",
    "--task-dataset", "/kaggle/input/datasets/takiwang/memebench-copytrading-task",
    "--seed", "42", "--paper-only", "--count", "1",
]

# Preview reads the dataset queue, with no key lookup or model request.
subprocess.run(command + ["--preview"], cwd=repo, check=True)

# Execute only after choosing the run size and API budget.
# env = os.environ.copy()
# env.update(
#     STEP5_API_KEY=UserSecretsClient().get_secret("STEP5_API_KEY"),
#     STEP5_BASE_URL="<issuer-provided HTTPS Responses base URL>",
#     STEP5_MODEL="step-5",
# )
# subprocess.run(command, cwd=repo, env=env, check=True)
```

The live call stays commented out so running this setup cell only previews the
queue. Use the actual mount paths for both datasets. Keep keys out of cell
text, command-line arguments and notebook outputs; share the small benchmark
results rather than environment dumps or private logs.

The Step-5 Responses adapter uses a portable projection of the candlestick input schema. It omits conditional-presence and timestamp-pattern keywords only from the provider request; argument descriptions, scalar bounds, canonical MCP validation, and the decision-time cutoff remain in force. This projection does not depend on provider-side enforcement of those keywords.

The [shared Simple Agent loop](../../../tasks/copy_trading_zeroshot/agent/README.md)
uses the same optional consultations, plain-text analyst reports and correctable
argument feedback as GPT Simple. The coordinator's final prediction is a Boolean.
