# Copy Trading V2: request for a private Kaggle Harbor pilot

**Historical admission record.** The fixed-cutoff five-minute live qualification below refers to the previous Modeling protocol. The current seeded Modeling task uses 30 × N seconds for live decisions and requires fresh hosted admission; this record does not qualify it. See [the current task](../tasks/copy_trading_modeling/README.md).


**Decision requested:** Can Kaggle validate one synthetic trial for the original
owner's `takiwang/copy-trading-v2` project without requiring public release,
running a model, or charging the account? This is a request for capability
confirmation, not an application, permission to publish, or a scheduled run.
The [Harbor partnership process](https://www.kaggle.com/benchmarks/build)
describes a public leaderboard. Private holdouts on a public benchmark are not
a substitute for a private pilot. We can supply synthetic signals and dummy
outcomes; the original trades, labels and per-case traces stay private.

| Capability to confirm | What would count as evidence on Kaggle |
| --- | --- |
| 1. Private original project, explicit cost boundary | A private task/version and a synthetic trial receipt visible only to the owner and authorized operators. Confirm no publication obligation and zero model calls or charges for this pilot before it is scheduled. |
| 2. One stateful trial and two clocks | One parent, a maximum 1,800-second fit phase ending with one sealed state, then 200 sequential decisions sharing one 300-second deadline. No per-row fanout, per-case clock reset or retry extending either window. |
| 3. Stage-bound tool transport | Name the supported executor-to-evaluator transport and identity policy. Reuse the existing evaluator and MCP interface: fit may read pre-cutoff history and seal; live may read only the current signal and submit its Boolean decision. No shell, filesystem or broad Oracle credentials on the participant side. |
| 4. Isolated final scoring | A participant cannot read evaluator inputs, labels, or verifier files, in either phase. Only a separate scorer receives the sealed decision ledger and outcome data. A complete synthetic run emits one aggregate; an incomplete one emits no score. |
| 5. Hard cancellation | Identify the host component that closes admission and reaps the participant and its descendants. Return a positive cancellation acknowledgment for the exact active hosted run. Separately document whether an in-flight upstream model request can be cancelled and whether billing stops; a Kaggle session ACK alone does not prove either. |
| 6. Correlated private receipts | Return provider run ID, task version, source digest, phase timing, ledger digest and scorer or cancellation outcome. Account for all 200 slots, including an unissued tail, without disclosing held-out labels. Preserve raw provider and evaluator receipts separately for reconciliation. |

## Evidence available now

* [Pinned source](https://github.com/realTaki/memebench/tree/3a9b28afb81ef5fb9bd80cdc5086a9c7ea0ac9b2),
  [protocol and isolation](../tasks/copy_trading_modeling/README.md),
  [SDK stage-tool adapter](../tasks/copy_trading_modeling/kaggle_tools.py), and
  [host cancellation contract](compatibility/hosted_cancellation/README.md).
* The owner-held source archive for that commit is 655,360 bytes, 60 source
  files plus a manifest, SHA-256
  `dfd4a7e21a498b42810c7ea524d5afe7e5db19f4a426e693730660080eed4b6d`.
  Manifest SHA-256:
  `484796939ae515d520dd2bbf281a54d55cf1f29258e78ff98b12cb59ed82b3f8`.
  No attached data or model calls; the local SDK adapter passed 19 checks.
* An earlier local synthetic integration completed 200/200 decisions, reaped
  201/201 participant workers and ran one isolated scorer. It predates the
  pinned adapter; neither result is a Kaggle-hosted run. The operator can
  provide redacted receipts on request rather than raw logs or private data.

## Smallest hosted acceptance

After Kaggle confirms capabilities 1–6, run two synthetic controls inside the
same private task version, using neither a model nor original data. First, a
deterministic participant performs fit, seals once and submits 200 fixed
decisions; verify a single scorer receipt. Second, hold one decision past the
shared live cutoff; verify deadline enforcement, remote termination, all 200
slots accounted for and no score. Keep the real dataset detached and production
execution disabled. These controls verify the hosted task boundary, not
cancellation or billing of a real inference call. If any capability needs a
separate partner grant, identify exactly which one before creating a task.
