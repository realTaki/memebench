# Licensing and attribution

## Repository code

MEMEBench's original repository code is licensed under [Apache-2.0](LICENSE), as recorded in [CITATION.cff](CITATION.cff). Material with its own notice retains that notice and its applicable terms. Cite MEMEBench and the exact code revision when using the software.

## Upstream software

The reference submodules retain their MIT licenses and copyright notices:

| Source | Pinned revision | Copyright and license |
| --- | --- | --- |
| [lyc0603/copytrading](https://github.com/lyc0603/copytrading/tree/b1cb1bc39974f07fce0f44c343975715215508d3) | `b1cb1bc39974f07fce0f44c343975715215508d3` | [2026 Yichen Luo, MIT](https://github.com/lyc0603/copytrading/blob/b1cb1bc39974f07fce0f44c343975715215508d3/LICENSE) |
| [lyc0603/meme](https://github.com/lyc0603/meme/tree/3c899a1fdc991d92986b6fb8cfd6039e4d2ca810) | `3c899a1fdc991d92986b6fb8cfd6039e4d2ca810` | [2025 Yichen Luo, MIT](https://github.com/lyc0603/meme/blob/3c899a1fdc991d92986b6fb8cfd6039e4d2ca810/LICENSE) |

When copying or adapting upstream code, prompts, or demonstrations, retain the applicable license and copyright notices and identify the source revision and changes. Installed SDKs, agent harnesses, model weights, and hosted services retain their own licenses or service terms. Record their exact versions in run reports; consult their own distributions for their notices.

## Research papers

Credit the research separately from the software:

- **Yichen Luo, Yebo Feng, Jiahua Xu, and Yang Liu.** *Resisting Manipulative Bots in Meme Coin Copy Trading: A Multi-Agent Approach with Chain-of-Thought Reasoning* (WWW 2026), [DOI](https://doi.org/10.1145/3774904.3792635). The [UCL record](https://discovery.ucl.ac.uk/id/eprint/10220650/) identifies its deposited accepted version as CC BY 4.0. The [arXiv v3 record](https://arxiv.org/abs/2601.08641v3) links a separate non-exclusive distribution license to arXiv. Identify the version used when reusing paper material.
- **Wenzhi Ding, Chen Lin, Yichen Luo, and Jiahua Xu.** *Decompose Market Manipulation Strategies: Evidence from On-chain Meme Coin Market* (2025), [DOI](https://doi.org/10.2139/ssrn.5953738). Its [UCL record](https://discovery.ucl.ac.uk/id/eprint/10220651/) directs reuse to the publisher's terms. Reference the paper by link and follow the terms of the version used for any reproduced material.

The [reference notes](reference/README.md) describe each paper's role in MEMEBench. Paper and code licenses apply to their respective works; dataset reuse follows the dataset's own terms.

## Benchmark data and contributed results

Data is distributed separately through Kaggle as [shared MEMEBench data V1](https://www.kaggle.com/datasets/takiwang/memebench/versions/1) and [CopyTrading examples V1](https://www.kaggle.com/datasets/takiwang/memebench-copytrading-task/versions/1). Use authorized releases and record both exact versions. Both V1 Kaggle cards now identify [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for MEMEBench's original organization, curation, annotations, task construction and result compilation. Both V1 releases remain private and unchanged. On 25 December 2026 UTC, [shared data V2](https://www.kaggle.com/datasets/takiwang/memebench/versions/2) corrected the packaged `LICENSE`, `README.md` and `DATA_SOURCES.md` to state the scoped CC BY 4.0 dataset grant and preserve the full Apache-2.0 software license and applicable third-party notices. The [twelve-file SHA-256 verification receipt](docs/kaggle-shared-license-refresh/verification.json) confirms all nine non-document files are byte-identical to V1. V2 is private and Ready; the separate task dataset stays V1. Existing experiments and release checks continue to use the pinned V1 inputs.

This scope does not assert exclusive rights over publicly recorded blockchain facts or relicense user-authored text, third-party valuations, upstream content or independent software. Preserve their applicable notices and permissions. Cite Taki Wang and the MEMEBench Contributors, link the exact dataset version and license, and indicate modifications when using the licensed material. Historical releases are separate.

For contributions, identify any third-party material and its source and preserve required notices. Submit the small result report and versioned notebook evidence described in [CONTRIBUTING.md](CONTRIBUTING.md). Keep credentials and detailed private logs out of the public submission. Before sharing notebook outputs, check that the dataset and provider terms permit the included material. Citation, access permission, and redistribution terms are recorded separately.
