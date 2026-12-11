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

Both the [built-in modern client](../tasks/copy_trading/agent/README.md) and
external agents consume the same role-scoped MCP tools and observation, not
Python objects or filesystem mounts. For each issued case, a trusted supervisor
starts one MCP service per role with the same opaque run binding:

```sh
python -B -m tasks.copy_trading.mcp --dataset /trusted/data --seed 42 --role coin --run-binding "$RUN_BINDING"
python -B -m tasks.copy_trading_original.mcp --fixture /trusted/case.json --reviewed-manifest /trusted/review.json --paper-split test --role coin --run-binding "$RUN_BINDING"
```

The modern launch selects an observed case from the pinned dataset and seed.
The original launch additionally requires independently reviewed paper membership
and split. Replace `coin` with the other role names for that same case. Only the
private supervisor maps the opaque binding to the case; it is neither a case ID
nor authentication. Install the pinned [MCP SDK dependency](../tasks/copy_trading/agent/requirements-mcp.txt)
for the services and clients.

The service uses stdio, with no network listener by default. Give the answering
runtime only the protocol streams through a trusted relay; do not give it a
generic command to launch a trusted service with its own arguments. Mount the
code and data read-only only under a dedicated service identity or container.
Keep the evaluator, raw Parquet, outcome fields, model credentials and privilege
sockets out of the answering runtime. A same-user direct stdio run is a smoke
test, not a filesystem or credential boundary. The MCP client reads the one
`memebench://case/observation` resource and calls only discovered role tools;
it cannot select a case, change the cutoff or invoke grading. External harnesses
can use any MCP client that supports this resource and structured tool output.

Verify frozen predictions with the same evaluator and score definition.
Keep attempted, valid, failed, timeout, runtime and usage receipts on the
private runner so reviewers can check the scoring denominator where authorized.
Public contributions contain the aggregate benchmark result and pinned run
configuration only; follow the [contribution guide](../CONTRIBUTING.md).
An offline mock establishes interface behavior, not measured quality.
