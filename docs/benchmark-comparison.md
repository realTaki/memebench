# Compare the built-in baseline with another agent

The modern MEMEBench reference app is for a participant who does not bring a
harness. Hermes or a different agent runtime can replace this answer-producing
layer; neither the baseline nor an external agent owns the sample selection or
the evaluator. The original-paper app is a separate experiment with separate
input and cohort requirements.

## Freeze a run before comparing agents

- Use the same immutable dataset version, task code revision, and ordered list
  of issued sample IDs. Record the sample population, seed, history eligibility
  and any time split. Seed alone is not a substitute for an ordered sample
  manifest across releases. Keep the manifest on the trusted runner.
- Use the same role-scoped schemas, point-in-time cutoff and tool response
  policy, including pagination, chart handling and any suppression of unlicensed
  or private data. The package's unrestricted trusted inspection API is not an
  additional contestant tool. Freeze the same tool-call/page/response budgets
  before measuring either participant.
- If Timing uses training Q25 thresholds, fit only on the matching training
  segment and pin the same profile for every participant. Mark the threshold
  unavailable if no profile is supplied. Do not fit on held-out observations
  or read answers while selecting a threshold.
- Record model identifiers, reasoning effort, and runtime settings separately.
  Match the model to isolate the effect of the harness; when models differ,
  report a system comparison rather than a harness-only result.
- For a matched three-role comparison, retain each role vote and apply a
  predeclared rule. The simple reference is two or more true votes out of three
  and is not a fitted paper rule. If a submission instead chooses its own policy,
  record it as part of that system. Do not change it after seeing the outcomes.

## Adapter boundary and reporting

The reference implementation lives under
[`tasks/copy_trading/agent_app/`](../tasks/copy_trading/agent_app/README.md).
For a role-matched external adapter, bind the same public policy to the issued
sample in the trusted driver:

```python
from tasks.copy_trading.agent_app.contract import bind_role_tools

bound = bind_role_tools("coin", task.for_sample(issued_sample))
schemas = bound.tool_schemas
# Marshal only schemas and the approved observation to the external runtime.
# Dispatch validated incoming calls to bound(name, **arguments) here.
```

Do not send the Python object, access credentials, or the evaluation driver into
the external runtime. If entrants are offered a more flexible open track,
declare its differing tool/role constraints separately.

The trusted evaluation driver gives an adapter the initial observation and the
bound role tool interface, then receives a decision. An adapter may use its own
model, prompts, or tool selection within the declared comparison. Put remote
and general-purpose agents in an execution context where they cannot access
unrestricted workspace files, labels, or scoring endpoints. Never expose the
raw dataset, trusted verifier, outcome fields, or full private tool logs as
model inputs. A local reference run does not grant someone else's agent the
owner's OAuth credentials.

Verify frozen predictions with the same evaluator and score definition. Report
planned, attempted, valid, failed or timed-out cases and scores with a clear
denominator. Report tool availability, runtime/usage, and baseline settings
rather than treating an offline mock as measured quality. No baseline score is
implied by the availability of the reference app.
