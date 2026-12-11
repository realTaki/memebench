# Opt-in private scratch recovery (v1)

Apply diagnostics.patch first, then recovery-after-diagnostics.patch. Existing configuration is unchanged unless the explicit environment setting is present.

```sh
MEMEBENCH_PI_RECOVER_SCRATCH_READ=1 <existing Pi launch command with original arguments>
```

Use stable treatment tag `pi-scratch-read-recovery-v1` on the new attempt artifact and preserve original attempts. This flag changes acceptance, not the prompts or tool outputs. Permit at most one native read failure per case, only `scratch_missing` or `scratch_offset_out_of_range`. Require a subsequent successful native read by the same role, valid MCP citations for that role, all three specialist reports, and a validated final Boolean. Path rejection, any second error, any relay/schema/provider error, or unrecovered read remains fatal.

Successful recovered cases emit private stderr `Pi scratch recovery` metadata containing protocol, count=1, fixed role and kind, recovered=true. No raw arguments, paths, traces or provider message is emitted. Capture the configured treatment tag in the attempt start receipt even when no recovery is needed. Keep these fields out of public result exports.

For the two provider interruptions, a single bounded unchanged-config retry with diagnostics is separate from this treatment. For token_history #369, prior logs establish only a Pi tool error and later complete reports; no Python relay diagnostic was retained. Thus schema rejection versus relay failure is not identifiable. This patch does not relax token_history behavior.

Offline fixture: `python3 benchmarks/copy_trading/pi-agent-session+GPT-6-Luna-Medium/recovery.test.py` (set `PYTHON` to the repository Python environment if needed; dependencies must already be installed). It uses the installed Pi loop plus synthetic MCP responses, makes no model requests, and tests successful recovery, disabled default, unrecovered read, second error, no evidence, and rejected path even after a later successful read.

## Step-5 bounded report and chart recovery (opt-in)

Set `MEMEBENCH_PI_STEP5_RECOVERY=1` for a **separate treatment** tagged
`pi-step5-recovery-v1`. The flag applies only to Step-5. Keep the default
configuration and its first-attempt results intact for historical comparisons.
The K-line schema, cutoff, tool evidence, scoring, and final Boolean contract
are unchanged. This treatment adds correction turns and changes error recovery,
so its results belong in a separately identified attempt. Record the flag and
source revision in the run receipt, including when no correction was needed.

A specialist that has already obtained evidence and returned a completed but
malformed report gets one format-correction prompt. The accepted correction must
have the original exact keys, a Boolean result, and one to three distinct issued
evidence IDs. When the original Boolean was valid, correction must preserve it.
A second malformed answer, unknown evidence, missing evidence, no prior MCP
call, provider interruption, or overlong output remains an error. The original
per-role turn bound and outer case deadline still apply.

For chart recovery, also give each trusted MCP process `--chart-diagnostics`.
The relay allows at most one chart retry per case, only for typed
`execute/ValueError` failures categorized as `parameter_dependency`,
`parameter_value`, or `size`. It returns a bounded correction message, never
the exception text or private input. The same role must subsequently obtain a
successful chart PNG and cite real chart evidence in its accepted report.
Missing diagnostics, cutoff violations, renderer failures, unknown errors,
any second chart failure, a text-only substitute or an unverified chart citation
retains terminal failure. A denied request still counts against the existing
MCP call budget. No request arguments are silently changed.

This repairs deterministic synthetic failure paths, not the unknown exact cause
of the historical Step-5 #84 failure: its original arguments were not retained.
Live paid validation requires separate budget approval.
