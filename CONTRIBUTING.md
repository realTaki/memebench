# Contribute to MEMEBench

We welcome new model or harness results, independent verification, and corrections. The built-in reference agent and external agents such as Hermes use the same evaluator-controlled MCP boundary. Do not open access to a contributor's machine, share credentials, or share the private dataset to coordinate a run.

## 1. Propose one experiment

Open an [evaluation proposal](https://github.com/realTaki/memebench/issues/new?template=evaluation.md) or join an existing issue. Name one model/harness configuration or one intended change, the question it answers, the comparable reference, and your compute/time budget. A small matched blind subset is the default entry point; no full dataset sweep is required. A larger run is welcome after the common subset, and is reported separately. The existence of a proposal does not grant access to private data.

Before running, agree on a versioned task, an authorized dataset snapshot, and a fixed ordered subset. Record the planned count, sampling method, seed, eligibility, split or time bounds, and an opaque manifest digest or evaluator run reference. Keep identities and labels with the trusted runner. Do not choose cases, rebalance the subset, or tune to the outcomes once the run starts. If compute limits require fewer cases, agree on the reduced subset in advance and state what the result can and cannot show.

## 2. Pin the comparison

Use [the comparison contract](docs/benchmark-comparison.md). Pin the code SHA, dataset version, arm-specific model/provider/harness revisions, reasoning settings, role-specific tools and schemas, budgets, evidence/privacy policy and aggregation rule before comparing. Keep Coin, Wallet, and Timing separate; give both systems the same case, authorized tools and decision cutoff. An agent must not read the Parquet, pick a new case, or invoke the scorer. Pin identical settings except the intended comparison variable; if both model and harness change, label it a system comparison.

Run **Modern** and **Original format** as separate protocols. Current V7 mint-cohort membership is only a token-level proxy; it is not independently verified membership or split in the authors' wallet-by-token experiment. For any original-paper result, resolve [the independent membership and outcome requirements](docs/author-paper-samples.md) before inference. Keep reconstructed inputs, historical reproduction claims, and smoke/usage runs distinct.

## 3. Submit a reproducible result or verification

Open a PR with the issue link, a short result, pinned runner recipe and exact completed-run evidence (a shareable aggregate receipt, or a private evaluator-attested receipt if access is restricted). An external reviewer should be able to inspect the configuration and reproduce the method with independently authorized access; do not link to public outputs that disclose case content.

Report planned, attempted, valid, failed and timed-out cases; use explicit denominators for all metrics. Include model/harness versions, tool budgets, timing and aggregate usage when available. Mark a mock, usage-only run, or incomplete comparison as such. Report disagreements or inconclusive evidence, including a failed replication, rather than cherry-picking runs. An independent verification should reproduce the accepted common subset before adding a larger one; link both receipts separately.

Submit only code, configuration safe to publish, docs and aggregate results. Do not include raw tasks or answers, case IDs, per-case labels, model transcripts, tool logs, third-party text, private links or credentials. Unit/integration tests, one-off smoke utilities and private processing stay under the local ignored processing directory per [AGENTS.md](AGENTS.md). Use `Closes #123` for a PR that fully resolves its linked issue and `Refs #123` for partial results. See [citation and data-release guidance](docs/data-release.md).

## Citation and research credit

Registered run reports must cite the canonical MEMEBench release and exact version used, include the code SHA, and add the release DOI once a verified DOI exists. Cite upstream work separately when applicable. Contributors making substantive research contributions may agree on manuscript authorship with the project team. Dataset use or leaderboard rank alone neither requires nor guarantees coauthorship.
