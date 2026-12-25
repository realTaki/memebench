# Data sources and terms for MEMEBench V1

## Data

The MEMEBench maintainers prepared this snapshot from merged v2/08c and Dot exports. The [project provenance notes](https://github.com/realTaki/memebench/tree/50b569a576366b49101eb8b0cac57b10589cd058/docs/data-release.md) and [upstream collection code](https://github.com/lyc0603/meme/blob/3c899a1fdc991d92986b6fb8cfd6039e4d2ca810/environ/snowflake_fetcher.py) describe the known lineage. Collection routes alone do not establish exact per-row origins.

| Files | Origin and changes |
| --- | --- |
| trading/trading.parquet | Solana swap exports projected to 13 fields, including normalized venues, identifiers and USD valuations. The upstream collector references Flipside through Snowflake. The exact export queries and pricing tables are unconfirmed. |
| trading/coin.index and trading/trader.index | MEMEBench generated these address-to-row mappings from the included swap table. |
| transfers/transfers.parquet | Merged and deduplicated on-chain transfers with a derived transfer identifier. |
| launches/launches.parquet | Merged token launch and graduation observations with research cohort tags. |
| tokens/tokens.parquet | Mixed Metaplex and other on-chain records, Pump.fun API metadata and off-chain JSON. |
| replies/replies.parquet | The upstream collector used the Pump.fun frontend replies endpoint. The private projection retains usernames and omits profile images. Two methods predict bot activity. These predictions do not establish identity. |

Access is limited to authorized use. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode) covers only MEMEBench’s original organization, curation, annotations, task construction and result compilation. It grants no blanket rights in underlying third-party data, user contributions, identifiers or price feeds beyond the licensor’s own rights. Provider terms and third-party rights remain applicable. Confirm the relevant permissions before any redistribution. Keep identifiable text and wallet history private.

## Software

The accompanying LICENSE identifies CC BY 4.0 for original project-authored dataset material and preserves the full original [Apache 2.0 license for MEMEBench code](https://github.com/realTaki/memebench/blob/50b569a576366b49101eb8b0cac57b10589cd058/LICENSE) in a separate software-only section. The two optional Python recipes reproduce annotations. Each preserves the MIT notice for [Yichen Luo’s prompt and examples](https://github.com/lyc0603/meme/blob/56788d3c871eedd156a0a3983254717cbee90222/environ/prompt.py#L8-L121), copyright 2025 Yichen Luo. These software licenses confer no rights to the underlying datasets.

See [project licensing and attribution](https://github.com/realTaki/memebench/tree/50b569a576366b49101eb8b0cac57b10589cd058/LICENSING.md) for the research references and separate upstream software notices. The paper by Yichen Luo, Yebo Feng, Jiahua Xu and Yang Liu on [meme coin copy trading](https://doi.org/10.1145/3774904.3792635) informs the task design.
