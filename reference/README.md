# MEMEBench references

This directory records the upstream code and papers used to compare MEMEBench's copy-trading protocol with the published methods. Maintain these references with MEMEBench and keep revisions pinned for reproducibility.

## Upstream code

| Submodule | Pinned commit |
| --- | --- |
| [`copytrading/`](https://github.com/lyc0603/copytrading) | `b1cb1bc39974f07fce0f44c343975715215508d3` |
| [`meme/`](https://github.com/lyc0603/meme) | `3c899a1fdc991d92986b6fb8cfd6039e4d2ca810` |

From the MEMEBench checkout, run `git submodule update --init` to fetch the pinned revisions.

## Papers

- [Copy-trading paper notes](copytrading-paper.md), Luo et al., arXiv 2601.08641 v3.
- [Market-manipulation paper notes](market-manipulation-paper.md), Ding et al., SSRN 5953738.

The notes link to the publisher-hosted PDFs.

## Optional sanitized prompt templates

The [ZeroShot](../tasks/copy_trading_zeroshot/harbor/instruction.md) and [Modeling](../tasks/copy_trading_modeling/harbor/instruction.md) instructions contain an identical optional, sanitized method-and-template section. It quotes the six generic `SYSTEM_INSTRUCTION_*_AGENT` and `PROMPT_*_AGENT` values from the authors' pinned [`CopyTrading/scripts/prompt.py`](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/scripts/prompt.py) and identical [`MEME/scripts_cs/prompt.py`](https://github.com/lyc0603/meme/blob/3c899a1fdc991d92986b6fb8cfd6039e4d2ca810/scripts_cs/prompt.py) (both source files SHA-256 `a2bfa331d235e2a583ecbbc3495f24f9648b871e51921bb82b77c3c953026de3`). The original strings retain their MIT copyright and permission notices: [2026 Yichen Luo, CopyTrading LICENSE](copytrading/LICENSE) and [2025 Yichen Luo, MEME LICENSE](meme/LICENSE). The same 2026 MIT notice is reproduced in the repository's existing [historical template module](../tasks/copy_trading_zeroshot/agent/prompts.py); see also [LICENSING.md](../LICENSING.md) for both notices and paper-specific terms.

Ding et al. provide empirical manipulation-feature definitions; Luo et al.'s [`mas_batch.py`](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/scripts/mas_batch.py) uses independent Coin/Wallet/Timing analyses, structured Boolean judgments and optional few-shot demonstrations. Their [`mas_training.py`](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/scripts/mas_training.py) combines confidences with validation-selected weights. The Agent-facing text summarizes the method without requiring it, without rewriting the original generic prompts, and without providing source links, full papers, demonstrations, concrete samples, fitted thresholds or results that could expose future evidence. The task objective remains simulated P&L; the reference cannot override its evidence/time/submission contract. Actual paper reproduction requires its own separate protocol and pinned source/data evidence.

The earlier V9 MEMEBench [prompt implementation](https://github.com/realTaki/memebench/blob/d73c187c5fdc1df6af82c47dc811229f5da5c779/tasks/copy_trading/agent/prompts.py) used upstream system strings with adapted point-in-time MCP observations and [`runner.py`](https://github.com/realTaki/memebench/blob/d73c187c5fdc1df6af82c47dc811229f5da5c779/tasks/copy_trading/agent/runner.py) required three specialists. These are historical adaptations, not original paper wording or current mandatory controls. The papers, full prompt source (including original `COT_*` examples and output schemas) and methods linked above are for researchers inspecting provenance outside scored trials; they must not be provided as live Agent evidence. A new instruction hash is a separate cohort even when only optional examples are added.
