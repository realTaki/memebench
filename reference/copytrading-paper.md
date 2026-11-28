# Resisting Manipulative Bots in Meme Coin Copy Trading

**Full title:** Resisting Manipulative Bots in Meme Coin Copy Trading: A Multi-Agent Approach with Chain-of-Thought Reasoning

**Authors:** Yichen Luo, Yebo Feng, Jiahua Xu, Yang Liu

**Version:** arXiv:2601.08641v3 (February 5, 2026); published in the Proceedings of the ACM Web Conference 2026.

[PDF (arXiv v3)](https://arxiv.org/pdf/2601.08641v3) · [arXiv record](https://arxiv.org/abs/2601.08641v3) · [Publisher DOI](https://doi.org/10.1145/3774904.3792635)

## Summary

The authors combine wallet, coin, and timing analyses in a multimodal LLM system that decides whether to copy a meme coin trade. The goal is to avoid following apparently profitable trades driven by concealed positions, artificial activity, or manufactured sentiment. On historical Solana data, the paper reports about 3% average simulated copier return per investment under its execution assumptions.

## Relevance to MEMEBench

This is the main reference for the copy-trading task and its three agent roles. Use §§5.1.1–5.1.3 and the appendix prompts when comparing task inputs and evaluation protocols, and the [pinned upstream implementation](https://github.com/lyc0603/copytrading/tree/b1cb1bc39974f07fce0f44c343975715215508d3) when checking how those inputs were actually built. Keep the original simulation results distinct from evaluations that expose only information available at the decision cutoff.
