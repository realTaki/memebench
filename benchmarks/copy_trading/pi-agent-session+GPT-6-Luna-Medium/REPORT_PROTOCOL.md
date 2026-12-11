# Canonical report treatment (opt in)

Set `MEMEBENCH_PI_CANONICAL_REPORTS=1` for new attempts tagged
`pi-canonical-reports-v1`. Default behavior remains the legacy report ordering
and citation acceptance. The opt-in treatment serializes reports in fixed
coin/wallet/timing order, and deduplicates repeated valid evidence IDs without
incorrectly labeling them partial. Unknown IDs remain partial and empty evidence
remains unverified. The maximum input evidence count stays three.

This may affect model input ordering and scratch-recovery acceptance; retain a
separate treatment tag and historical attempts. It does not repair past results.

The selected protocol is emitted as a fixed stderr line. For durable trace runs,
store this protocol in the private launcher receipt alongside the attempt path.
