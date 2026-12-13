# Specialist citations

The prompt requests one to three citations. A longer initial list does not
invalidate a specialist's Boolean judgment or trigger another model request.
Each specialist must successfully call its own MCP. Only distinct facts issued
to that role are passed to the coordinator, in citation order. Unrecognized
IDs are dropped; if none match, the judgment is marked unverified.

This can change what the coordinator sees. Identify new runs separately as
`pi-tolerant-citations-v1`; reproduce older published results at their pinned
execution commits. The optional Step-5 correction treatment retains its
separate rules for an explicit format-correction turn.

## Canonical report treatment (opt in)

Set `MEMEBENCH_PI_CANONICAL_REPORTS=1` for new attempts tagged
`pi-canonical-reports-v1`. Default behavior retains the legacy report ordering
and handling of duplicate IDs. The opt-in treatment serializes reports in fixed
coin/wallet/timing order, and deduplicates repeated valid evidence IDs without
incorrectly labeling them partial. Unknown IDs remain partial and empty evidence
remains unverified.

This may affect model input ordering and scratch-recovery acceptance; retain a
separate treatment tag and historical attempts. It does not repair past results.

The selected protocol is emitted as a fixed stderr line. For durable trace runs,
store this protocol in the private launcher receipt alongside the attempt path.
