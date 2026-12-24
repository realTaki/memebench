# Private Pi execution trace

Opt in with the adapter input field (the launcher owns this path):

```json
{"local_trace":{"path":"/workspace/memebench/processing/runtime/pi-agent-session-local-traces/item-256-attempt-2.jsonl","item":256,"sample_id":"the queue sample ID"}}
```

The example is an additional job field; retain the normal arm and MCP fields.
Create a new trace file for each attempt. `processing/` stays ignored. Newly created
trace directories are 0700, files are exclusive-create 0600. An existing leaf
directory must already be owner-owned 0700. Symlink ancestry, existing files and
unsafe paths are rejected with the fixed stderr message `Pi local trace unavailable`.
No model, MCP, recovery or scoring settings are changed by enabling this trace.

Protocol: `pi-local-trace-v2`. Events record role/tool start and end, bounded
allowlisted argument summaries, relay queued/dispatched/received/error stages,
assistant stop state, specialist analysis length, parsed parent
Boolean, measured usage snapshots and final accepted/error/timeout state.
The finish record includes the first tool error and same-role success before/after
it. Scratch reads link to the last successful same-role write by hashed filename.
Content summaries retain character and line counts, not text. Paths, addresses,
tool-call IDs and other strings use per-file keyed hashes; the key is
not persisted. The sample ID uses a deterministic SHA-256 digest (stringified for numeric IDs),
so it can be checked against the private queue. The numeric queue item and
caller-selected filename additionally bind the trace to the attempt ledger. The same hash can only be compared within one file.

Trace records never contain raw prompts, responses, tool output, auth, environment,
private filenames or unrecognized argument keys. Unknown keys are counted. Known
numeric arguments such as offset/limit retain bounded values. Strings include
hash/length, paths include relative/absolute/traversal class. Provider string
classification remains a conservative hint, not attribution of server failure.

The adapter emits completed decisions, timeouts and explicit error receipts.
Partial usage may be present on failures. Usage is flushed per completed
metered response. An external SIGKILL may leave no finish record; read that
as interrupted, not accepted. Unknown/unmetered usage stays null.

Events are bounded at 2,048 and approximately 1 MiB plus one terminal summary;
there are at most 64 summarized errors and 256 active call links. `truncated` is
reported on the final record. The trace is best-effort: malformed instrumentation
or disk failure preserves benchmark execution rather than changing predictions.
