# Simple agent + GPT-6.3 Astra (Medium)

Use the shared [Simple OAuth instructions](../simple-agent+GPT-6-Luna-Medium/agent/README.md).
This is the current Astra arm. It requests `gpt-6.3-astra` at `medium` using the
participant's own ChatGPT subscription via Pi's Codex OAuth login. The account
must have access to this exact model. The runner uses no paid API fallback.

Keep 6.2 runs in their [original arm](../simple-agent+GPT-6.2-Astra-Medium/).
Start 6.3 at offset zero; never combine the two models in one result.
