# Compare the built-in baseline with another agent

The modern MEMEBench reference app is for a participant who does not bring a
harness. Hermes or a different agent runtime can replace this answer-producing
layer; neither the baseline nor an external agent owns the sample selection or
the evaluator.

## Freeze a run before comparing agents

- Use the same immutable dataset version, task code revision, and ordered list
  of issued sample IDs. Record the sample population, seed, history eligibility
  and any time split. Seed alone is not a substitute for an ordered sample
  manifest across releases. Keep the manifest on the trusted runner.
- Use the same role-scoped schemas, point-in-time cutoff and tool response
  policy, including pagination, chart handling and any suppression of unlicensed
  or private data. The package's unrestricted trusted inspection API is not an
  additional contestant tool. Use the canonical task-defined time/resource budgets, not additional Harness-specific tool limits.
- If Timing uses training Q25 thresholds, fit only on the matching training
  segment and pin the same profile for every participant. Mark the threshold
  unavailable if no profile is supplied. Do not fit on held-out observations
  or read answers while selecting a threshold.
- Record model identifiers, reasoning effort, and runtime settings separately.
  Match the model to isolate the effect of the harness; when models differ,
  report a system comparison rather than a harness-only result.
- Under `agent-autonomy-v2`, use each coordinator's final decision.
  It may call the same 18 data tools directly and consult any subset of
  analysts, repeatedly or not at all. Analyst messages are unverified text,
  not votes or machine-checked citations. Do not pool these runs with historical
  mandatory-delegation or structured-report results.

## Adapter boundary and reporting

Use the [current native Harbor entry](../tasks/_harbor/README.md) for each [model/Harness profile](../benchmarks/README.md#run-a-configuration). The same trusted MCP service and read-only release serve the two task protocols. Only the Agent container runs its own native model/Harness and local analysis tools; it receives the case observation and role-scoped MCP tools (or the chronological Modeling session). The evaluator alone selects and seals the roster, controls as-of time and scores the decisions. Raw Parquet data, outcome fields and host privilege sockets are never mounted in the Agent. Native model login is a runtime-only Agent mount, and provider calls go directly to the declared provider rather than through an MCP or model relay. The earlier standalone stdio launcher is not a live execution entry; reproduce an old published result at its pinned Git revision.

Verify frozen predictions with the same evaluator and score definition.
Keep attempted, valid, failed, timeout, runtime and usage receipts on the
private runner so reviewers can check the scoring denominator where authorized.
Public contributions contain the aggregate benchmark result and pinned run
configuration only; follow the [contribution guide](../CONTRIBUTING.md).
An offline mock establishes interface behavior, not measured quality.
