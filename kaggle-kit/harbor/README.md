# Local Harbor trials

Two containers run while a participant is active: Harbor’s `main` agent and an evaluator-owned `mcp-server` on a private Compose network. Only the latter receives read-only mounts of the shared data and examples (and V2’s private roster). Scoring runs in that sidecar **after** Harbor stops the participant. A fresh verifier container then receives only the aggregate result from the sidecar; it never mounts the dataset. Do not expose the sidecar’s port on the host.

Use Docker with Compose and the [Kaggle starter](https://github.com/Kaggle/kaggle-benchmark-harbor-starter-template)'s Harbor version: `uv tool install 'harbor==0.15.0'`. Run from the checkout with existing Docker access:

```sh
benchmarks/copy_trading/harbor/run.sh --agent oracle
benchmarks/copy_trading_v2/harbor/run.sh --agent oracle
```

These use invented read-only fixtures, no credentials, model calls or real trades. Checked aggregate receipts: [ZeroShot](../../benchmarks/copy_trading/harbor/qualification.json) and [V2](../../benchmarks/copy_trading_v2/harbor/qualification.json). ZeroShot exercises one issued case (three specialist endpoints, one Boolean, 300 seconds per case). V2 exercises one fit and 200 sequential live decisions (1,800 seconds + 300 seconds total for live). A new MCP client connection per stage/ordinal cannot use its previous scope; the V2 answering process is still one Harbor agent, not 201 isolated model contexts.

For a **separately authorized local model run**, supply original release mounts and choose an existing profile: `--preset astra-medium` (Codex) or `--preset neon-medium` (Antigravity CLI), or `--agent HARNESS --model MODEL`. Configure the underlying harness per its [Harbor documentation](https://docs.harborframework.com/agents). Model availability depends on the provider and account. V1 also accepts `--case N` in the paper/seed-42 cohort (one trial per question); V2 requires a directory containing only the private, owner-readable `roster.json` and its separately pinned SHA-256:

```sh
benchmarks/copy_trading_v2/harbor/run.sh --preset astra-medium \
  --shared /path/to/shared --examples /path/to/examples \
  --roster /private/approved-roster --roster-sha256 "$APPROVED_SHA256"
```

The launcher builds the local evaluator from tracked source, not the entire working directory. Harbor writes private trial output to `processing/harbor-jobs/` unless `--jobs-dir` is supplied. Inspect `<job>/<trial>/result.json` and the matching `artifacts/evidence/result.json`. A complete score reports scored cases and aggregate simulated P&L. Missing/late decisions cannot pass verification. Keep provider logs, credentials, private roster and per-case data out of published results.

**Kaggle:** this is a local Docker environment, not a registered or hosted Kaggle benchmark. On a supported hosted runner the original Kaggle Datasets belong only in the evaluator container. Do not use local host bind paths or assume a two-container local pass proves hosted dataset delivery, model cancellation, isolated model memory, private artifact retention, or authorized publication. The [hosted admission checklist](../harbor-private-admission.md) remains separate.
