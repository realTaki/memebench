# Modern MEMEBench reference: simple_agent

This baseline combines a coordinator with optional Coin, Wallet and Timing analysts. Both the built-in agent and external agents such as Hermes must use the same role-bound MCP services. The data owner selects the case, cutoff, timing training profile, permissions and reply-text policy before issuing the connections. Match all of them and the dataset revision when comparing runs; see the [benchmark comparison protocol](../../../docs/benchmark-comparison.md).

| Topic | MCP tools available to the coordinator and every specialist |
| --- | --- |
| Coin | `token_metadata`, `token_market_summary`, `token_history`, `token_replies`, `token_transfers`, `token_launches`, `token_early_buy_signals`, `token_ohlcv`, `token_gradual_bundle_evidence`, `token_bump_evidence`, `token_comment_bot`, `token_candlestick_chart` |
| Wallet | `wallet_rolling_returns`, `wallet_closed_projects`, `wallet_open_positions`, `wallet_history` |
| Timing | `timing_amount_quantity`, `timing_entry_context` |

## Try one case offline

From the repository root:

```sh
python -m pip install -r tasks/copy_trading_zeroshot/agent/requirements-mcp.txt
python -m tasks.copy_trading_zeroshot.synthetic_example
```

The [synthetic example](../synthetic_example.py) starts three real MCP connections,
runs `simple_agent` with scripted model responses, then scores the decision on the
operator side. The coordinator weighs a suspicious Coin signal
against favorable Wallet and Timing reports. Its `false` prediction scores
`correct: true`. The demo uses no dataset,
credentials or model calls. This is a wiring demonstration, not a benchmark score.

## Native Harbor execution

Use the configured [benchmark entry](../../../benchmarks/README.md#run-a-configuration). The task/evaluator owns evidence reads, bindings and replay; the Agent's real native model/Harness obtains its own runtime login and uses local files and tools. The old standalone OAuth/login and role-specific RPC/model executables are archived in [Git at c7d3fc8](https://github.com/realTaki/memebench/tree/c7d3fc899e70eadd0dfff3911b4e5439c02be3d9/tasks/copy_trading_zeroshot/agent); existing result provenance retains the exact original source revision.
