# Modeling — GPT-6 Luna Medium + Simple Agent (dynamic v4, seed 42 / 200)

One complete native Harbor run on 25 December 2026 UTC. This is the first
completed **progressive-history** condition: fit before seeded cutoff T, then
history opens strictly before each current signal's time and first-buy block.
It is not a fixed-T result, a ZeroShot run, or a v5 metadata-enriched result.
The initial signal includes token and wallet addresses plus first-trade data;
launch name and symbol are available by querying permitted history, not
included directly in the initial signal. No other harness completed v4.

| Metric | Result |
|---|---:|
| Accepted / requested signals | 200 / 200 |
| Follow / skip | 3 / 197 |
| Gross buy capital | $4.0039395929 |
| Realized P&L | −$1.1901319416 |
| ROI | −29.7240% |
| Fit time (agent sealed early) | 22.2687 s |
| Live time | 734.0876 s |
| Fit + live per signal | 3.78178 s |
| Complete Harbor wall time (includes setup and verifier) | 772.2595 s |
| Native trials completed / errors / timeouts | 1 / 0 / 0 |
| Provider terminal responses | 420 / 420 HTTP 200 |
| Input / cached input / output tokens | 14,064,748 / 14,005,260 / 9,291 |
| Input-token weighted cache hit | 99.5770% |
| Estimated total API-equivalent cost | $0.1506469 |

The deterministic [all-follow reference](all-follow-paper-seed42-200.md)
uses the same 200-case Modeling cohort and is not an inference run. No
actual trades were placed. P&L follows the existing normalized USD replay;
API-equivalent cost is separately estimated from the [Luna model rates](https://developers.openai.com/api/docs/models/gpt-6-luna)
($0.10/M uncached input, $0.01/M cached input, $0.50/M output). It is not a
subscription invoice and excludes any unreported cache-write premium.

## Observed retrieval and decisions

The persistent session queried three trading pages (21,000 returned rows
before any deduplication) during fit, wrote a script concatenating and
deduplicating the pages and printing their shape, and sealed after 22.27 s.
No trained predictive artifact was observed. For signals 1–6 it made ten
history queries and four local shell calls. The queries for signals 4 and 5
both returned 1,000 rows successfully in approximately 10.47 s and 9.30 s;
the session did not read these returned files before deciding. For signals
7–200 it made 194 current-signal calls and 194 explicit Boolean submissions
but **no additional history queries or local shell calls**. The median
issue-to-accept latency for these 194 signals was 1.56 s. All seven local
shell calls exited successfully, and all 13 history queries returned normally.

The agent followed signals 1, 2 and 108. The wallet for signal 108 had occurred
at signal 5, but the token differed. This does not establish that the agent
remembered or used a particular feature. After 20 decisions the harness
continued the same session from evaluator state; it did not reset model
context or manufacture decisions. There is no visible model statement
explaining the change in retrieval strategy. These observations describe an
unusual decision pattern, not evidence of why the model behaved this way.
No timeout, default skip, failed query or failed shell command accounts for
the pattern. Significant live and fit time budgets remained unused.

## Provenance and verification

- Execution source [`2aa8d21`](https://github.com/realTaki/memebench/commit/2aa8d21084a1d8d0d3016f5c4d9f5f3e185d54fc);
  exact qualified evaluator/scorer audit [`5adec11`](https://github.com/realTaki/memebench/commit/5adec11d9b32a6f7effcf7bf490ed84adf53ebd9).
- One native-direct provider session, returned identity `gpt-6-luna`,
  configured medium effort; actual Agent 1 CPU / 6 GiB, shared MCP 2 CPU /
  8 GiB, swap disabled, four-core aarch64 host. The concurrently running
  v3 ZeroShot Pi Agent intervals overlapped fit by 15.92 s and live by
  474.83 s (20 live-overlapping trials). This is observed overlap, not a
  measure of MCP contention.
- `load_modeling` validated the complete native result, exact task instruction
  and committed source, runtime overlay/image provenance, provider identity,
  independent verifier, and all 200 ordered opaque identities and durable
  history bounds. The ordered cohort SHA-256 is
  `8e47e6f32f31feaaa30f285ad1322a2263e11f29ebb33689490d204d6cce24f2`.
- The [machine-readable report](native-direct-pnl-v4-dynamic-simple-seed42-200.json)
  contains exact receipt hashes, timing and provider meter, prompt and
  configuration hashes, and aggregate session observations. Original session
  questions, answers, query files, and evaluator evidence are retained in the
  private run archive; raw coordinates, sample IDs and session text are not
  published.
