# Cancelling one hosted Copy Trading V2 run

**Only the evaluator's external control plane uses this adapter.** It never
schedules a run, discovers credentials, retries, or changes benchmark
admission. The local supervisor and scorer must independently close
execution and decision admission at the evaluation deadline; put the
management call in a **separately bounded process** outside the hosted job.
The stock Kaggle HTTP client does not set a per-request network timeout.
The adapter's separate acknowledgement grace measures when an ACK arrives;
it does not itself bound the synchronous request or extend the score window.
Supply both deadlines in the external controller's own monotonic clock
domain. Never compare an unconverted hosted worker's monotonic reading
to the external controller's reading.

1. Save the **same authenticated scheduling response** for one authorized
   task version and one model version. Use only its positive numeric
   `run_id` from a newly scheduled result, not the process-local `pyRunId`,
   an older run, a task slug, or a candidate-wide cancel.
2. At or after the hard cutoff, pass that response, the two approved version
   IDs and both monotonic deadlines to `adapter.cancel_one_scheduled_model_run`.
   Supply the authorized, non-verbose, official
   `KaggleClient.benchmarks.benchmark_tasks_api_client` from the external
   bounded controller. The adapter sends exactly `runIds: {ids: [run_id]}`
   and `includeActive: true`.
3. `active_terminated_count == 1` confirms Kaggle terminated that hosted
   session. The explicit `active_termination_ack_within_grace` gate accepts only
   that count observed before the separate grace ends. A queue-only count is a different result; a zero count, network
   error, missing/malformed response or late observation is not a timely
   active ACK. An ACK timestamps the controller's observation; it doesn't
   establish that the session or its inference stopped by the scoring cutoff.
   Never credit a late result. Hold the strict inference gate off.

The live serving SDK `kaggle_benchmarks==0.6.3` uses Chat Completions or Gemini
`generateContent`, neither a verified cancellable per-inference job on this
Model Proxy. Kaggle's task-session ACK cannot prove that an upstream provider
aborted the inference or stopped charging. Record local worker reap, hosted
session ACK, provider inference ACK, and billing separately.

## Run the offline operator fixture

Set up the [local compatibility environment](../README.md) first. Obtain the
official [`kagglesdk` 0.1.40 wheel](https://pypi.org/project/kagglesdk/0.1.40/#files)
without installing it; its required SHA-256 is in `requirements.in`. The
fixture loads that exact wheel in a clean process and uses the real generated
Kaggle API and HTTP serialization with a fake `send`. It sends no requests,
uses no credentials, and requires no Kaggle login.

```sh
kit=/absolute/path/to/memebench/kaggle-kit/compatibility/hosted_cancellation
work=/absolute/path/to/memebench/processing/copy-trading-v2-sdk-compat
(cd "$kit" && sha256sum -c SHA256SUMS)
env -i PATH=/usr/bin:/bin HOME="$work/empty-home" TZ=UTC \
  "$work/.venv/bin/python" -I -B "$kit/test_adapter.py" \
  --wheel /absolute/path/to/kagglesdk-0.1.40-py3-none-any.whl
```

If an evaluator later needs the actual authorized adapter environment, add
only this extra hash-pinned wheel (`uv pip install --require-hashes --no-deps
-r requirements.in` targeting the operator venv) to the existing locked
compatibility dependencies. This fixture does not authorize that live step.

Source: the official 0.1.40 wheel's
`benchmarks/types/benchmark_task_run_service.py:35–37` (new run ID),
`benchmarks/services/benchmark_tasks_api_service.py:41–55` (cancel RPC),
`benchmarks/types/benchmark_tasks_api_service.py:1676–1799` (request/ACK),
`kaggle_http_client.py:82–107` (transport), and
`models/services/model_proxy_api_service.py:9–41` (public proxy surface).
The [Kaggle CLI wait option](https://github.com/Kaggle/kaggle-cli/blob/52b3af22bbfe63d621b7be10303b0ee9d5058eb9/docs/benchmarks.md#L258-L301)
polls; stopping the CLI isn't task cancellation.
