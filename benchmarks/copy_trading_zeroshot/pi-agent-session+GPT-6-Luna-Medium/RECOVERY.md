# Pi error handling

Pi reports unknown tool names, invalid arguments and scratch-file mistakes to
the calling session. The coordinator or analyst can correct the request,
change tools or proceed without it. An error is not an observation. A later
valid decision is not discarded merely because a tool input was rejected.
Case identity, decision-time cutoff and private scratch isolation still apply.

A completed, fully metered analyst response with no text gives the coordinator
`{role, status: "error", error: "missing_specialist_analysis"}` for that
consultation. Other consultations may still be running. Each checks its own
usage receipts, even when two analysts have the same role. The coordinator
can decide with the available evidence or ask again.

A broken relay, failed MCP execution, output-policy violation, incomplete
provider response or missing usage receipt is an operational error, not a
negative vote. An invalid final decision is an output error. Both kinds
produce `status: error` with `follow: null`; retain the measured usage rather
than substituting a prediction. A case that exhausts its shared deadline is
recorded separately as a timeout.

This is the default behavior across Pi arms. Earlier opt-in recovery and
citation treatments require their recorded revisions; they are not switches
on this protocol.
