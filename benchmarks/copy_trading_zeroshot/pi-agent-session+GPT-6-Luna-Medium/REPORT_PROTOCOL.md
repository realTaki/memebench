# Specialist analysis

The coordinator may decide on its own, use the case tools directly, or request
one or more analysts. A role may be consulted again. Each consultation runs
in a fresh Pi session, with access to the same observation window and MCP
catalog. All work shares one case deadline (300 seconds by default).

The coordinator receives a list of `{role, analysis}` objects in request
order. The adapter supplies the role and forwards the analyst's completed,
nonempty text. It does not extract votes, invent citations or certify claims.
The coordinator decides which analysis to trust and whether to check details.
Only its final `{"prediction": true}` or `{"prediction": false}` is scored.

Neither specialist text nor raw tool responses belong in result rows. To
reproduce an earlier vote-and-citation run, use its recorded source revision.
Do not combine those attempts with the current protocol.
