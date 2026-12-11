# Copy Trading benchmarks

每组有启动脚本 `run.sh` 和历史汇总 `result.json`。队列在 [任务目录](../tasks/copy_trading/)，跟单任务共用的启动逻辑在 `copy_trading/launch.py`。

```sh
arm=benchmarks/copy_trading/simple-agent+GPT-6-Luna-Medium
"$arm/run.sh" --dataset . --seed 42 --count 10 --paper-only --preview
"$arm/run.sh" --dataset . --seed 42 --count 10 --paper-only --adapter /path/to/my-agent
```

从仓库根目录运行，使用已安装[任务依赖](../tasks/copy_trading/)的 Python（可通过 `PYTHON` 指定）。运行第三方 Agent 前，使用 Node.js 22.19+ 并执行 `npm ci --prefix benchmarks/copy_trading`。相同数据版本、seed、count 和筛选产生相同队列；`--offset 4` 从第 5 项继续。预览只打印样本号。逐题输出可重定向到组内 `decisions.jsonl`，Git 会忽略。 每题的 `status` 区分已作答、超时和报错。超时置 `follow=false`，在经济回放中记零投入和零盈亏；报错仍需单独处理。

**适配器。** `--adapter` 指向本地已配置的单题程序。脚本对每题通过标准输入传入 `{"harness":"…","model":"…","effort":"medium","mcp_config":"…"}`；程序从仓库根目录启动，标准输出返回 `{"follow":true}` 或 `{"follow":false}`。MCP 配置提供 coin、wallet、timing 三个仅针对本题的角色入口；控制程序只把对应观察和工具交给模型。[Pi](copy_trading/pi-agent-session%2BGPT-6-Luna-Medium/) 和 [Codex SDK](copy_trading/codex-sdk%2BGPT-6-Luna-Medium/agent/) 自带适配器和安装说明，可以直接使用各组的 `run.sh`；Simple 使用相应的单题控制程序。在线推理需配置自己的模型访问。这是新运行的接入协议；历史批次使用另行部署的控制程序。

**历史结果。** `copy_replay` 覆盖 Batch01 的 500 个钱包×代币位置，其中 498 个可回放，2 个因同区块买卖顺序不清而排除。首买记 $1，后续按源钱包等比例加减仓。`gross_buy_usd` 是累计买入，`realized_pnl_usd` 是已实现盈亏，`return_pct` = 已实现盈亏 ÷ 累计买入 × 100。回放假设同价、零延迟、零费用。`matched_classification` 对应各组共同纳入的 489 项。运行诊断和 token 用量保留在本地。新队列与历史批次分开报告。


### Step-5 comparison arms

The Simple, Pi and Codex SDK Step-5 arms use `step-5`, reasoning effort `medium`,
and an explicit HTTPS Responses base URL. Export `STEP5_API_KEY`,
`STEP5_BASE_URL` and `STEP5_MODEL=step-5` from the operator's private configuration.
Simple uses an API-key transport, Pi uses its native Responses provider, and
Codex SDK uses an isolated custom Responses model provider. No fallback to
OpenAI credentials occurs in these arms.

For a paired comparison with the published Batch01, use its operator-owned
roster with the matching canonical dataset. The seeded queue on newer dataset
releases is a different cohort. The roster loader checks the sample ID at each
recorded Parquet position before supplying model-safe fields to the adapter.

```sh
arm=benchmarks/copy_trading/simple-agent+Step-5-Medium
"$arm/run.sh" --dataset /path/to/dataset --seed 42 --paper-only \
  --sealed-batch01 /path/to/batch01-manifest.json --count 1 --case-timeout 780 --preview
```

The same command without `--preview` is a one-case live smoke. The output keeps
usage local, distinct from benchmark accuracy. Codex SDK counts metered SDK
turns; those are not individual HTTP requests. The Simple and Pi counters
report adapter calls and separately identify calls with provider token counts.
Explicitly report any horizon, tool, harness-version or prompt differences
before treating historical numbers as a model-only comparison.

### Step-5 recovery comparisons

The standard run keeps the original report and chart rules. To test recovery
in a separately labeled comparison, add `--specialist-protocol
legacy_json_repair_v1` for Simple, or set `MEMEBENCH_PI_STEP5_RECOVERY=1` and
pass `--chart-diagnostics` for Pi. Simple allows one tool-free format
correction inside its existing turn budget. Pi keeps the citation limit and
valid Boolean judgment; a chart retry requires a fresh image and citation
from the successful call. Recovery modes are off by default and stamped on
each attempted row. The chart schema is unchanged.

Use `--offset N --stop-offset M` with the original seed, count and sample
filter to inspect or run the next range. Add `--preview` to verify the same
queue without calling a model. Keep detailed logs, usage and ledgers local.
With `--chart-diagnostics`, the Coin MCP supplies a bounded error category
to supporting adapters; capture standard error locally.
