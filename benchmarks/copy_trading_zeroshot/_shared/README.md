# Shared benchmark-side adapters

- `step5/`: common credential/endpoint preflight and Responses-provider
  helper for the three `*+Step-5-Medium` configurations. Kept once because
  all three arms use the same StepFun credentials and endpoint contract.
- `runtime.mjs`: Kaggle's model-independent Pi/Codex runtime version and
  native isolation preflight, run before opening provider secrets.

These are benchmark implementation details. An independent benchmark
may supply its own adapter without importing this directory; the task's
MCP, input, output and scoring contracts remain unchanged.
