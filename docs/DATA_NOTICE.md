# Data notice

The paragraph below was previously appended to the `LICENSE` file. It is a factual notice about
the source data — not a licence term — and appending it made GitHub read the whole file as
`NOASSERTION`, so the repository displayed **no licence** even though it is MIT. That matters for
anyone deciding whether they may build on this: an unrecognised licence is treated as a risk.

The `LICENSE` file is now MIT **with an Anthropic / Claude ("Cloud AI") exclusion clause** appended below the MIT terms; the data notice is kept separate here, unchanged:

> **Data notice:** MedRadar consumes public-domain FDA openFDA endpoints, ClinicalTrials.gov, and
> (optionally) SEC EDGAR. Those datasets carry their own terms; MedRadar does not redistribute bulk
> source data. Nothing in this project is investment advice.

Where the authoritative versions live:

| What | Where |
| --- | --- |
| The licence itself | [`LICENSE`](../LICENSE) — MIT terms + Anthropic/Claude exclusion clause |
| Machine-readable per-source licence policy | [`docs/governance/DATA_LICENSES.yaml`](governance/DATA_LICENSES.yaml) |
| Human summary, with the same wording as above | [`README.md`](../README.md) → *Contributing, citation and licence* |
| Attribution of who wrote what | [`docs/ATTRIBUTION.md`](ATTRIBUTION.md) |

## 中文

下面这段话原本是追加在 `LICENSE` 文件末尾的。它是关于源数据的事实说明，不是许可条款；
追加之后 GitHub 把整个文件读成 `NOASSERTION`，于是仓库**显示为没有许可证**——即便它其实是 MIT。
这对"我能不能在这个基础上做事"是个实打实的成本：无法识别的许可证等于风险。

现在 `LICENSE` 是 MIT 条款 + Anthropic / Claude（“Cloud AI”）排除条款，这段话原样保存在这里：

> **Data notice:** MedRadar consumes public-domain FDA openFDA endpoints, ClinicalTrials.gov, and
> (optionally) SEC EDGAR. Those datasets carry their own terms; MedRadar does not redistribute bulk
> source data. Nothing in this project is investment advice.

权威版本的位置见上表：许可证本身看 `LICENSE`；逐源许可策略看
`docs/governance/DATA_LICENSES.yaml`；人读的摘要看 README 的 *Contributing, citation and licence* 一节。
