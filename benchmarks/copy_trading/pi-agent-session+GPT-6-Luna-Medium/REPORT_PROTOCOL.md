# Specialist citations

In `optional-delegation-v1`, consultations and data calls are optional.
An analyst can return a Boolean judgment with an empty evidence array.
Only distinct facts issued to that session are sent to the coordinator.
Unknown IDs are dropped; if none match, the report is marked unverified.
Use the original execution commits for historical mandatory-delegation runs.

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
