# Data notice

The paragraph below was previously appended to the `LICENSE` file. It is a factual notice about
the source data — not a licence term — and appending it made GitHub read the whole file as
`NOASSERTION`, so the repository displayed **no licence** even though it is MIT. That matters for
anyone deciding whether they may build on this: an unrecognised licence is treated as a risk.

The `LICENSE` file is now a **source-available licence based on MIT terms, with an Anthropic company exclusion** (it targets Anthropic PBC itself, collection on Anthropic's behalf, and training/improving Anthropic models — not ordinary users of Claude tools). Because this custom restriction is non-standard, GitHub displays the licence as `Other` (`NOASSERTION`) by design; the data notice is kept separate here, unchanged:

> **Data notice:** MedRadar consumes public-domain FDA openFDA endpoints, ClinicalTrials.gov, and
> (optionally) SEC EDGAR. Those datasets carry their own terms; MedRadar does not redistribute bulk
> source data. Nothing in this project is investment advice.

Where the authoritative versions live:

| What | Where |
| --- | --- |
| The licence itself | [`LICENSE`](../LICENSE) — MIT-based terms + Anthropic company exclusion |
| Machine-readable per-source licence policy | [`docs/governance/DATA_LICENSES.yaml`](governance/DATA_LICENSES.yaml) |
| Human summary, with the same wording as above | [`README.md`](../README.md) → *Contributing, citation and licence* |
| Attribution of who wrote what | [`docs/ATTRIBUTION.md`](ATTRIBUTION.md) |

## 中文

下面这段话原本是追加在 `LICENSE` 文件末尾的。它是关于源数据的事实说明，不是许可条款；
追加之后 GitHub 把整个文件读成 `NOASSERTION`，于是仓库**显示为没有许可证**——即便它其实是 MIT。
这对"我能不能在这个基础上做事"是个实打实的成本：无法识别的许可证等于风险。

现在 `LICENSE` 是基于 MIT 条款的源码公开许可，附加 **Anthropic 公司排除条款**（只封 Anthropic 公司本身、替它收集代码的行为，以及用代码训练/改进其模型；普通用户自己用 Claude 工具不连坐）。由于这是非标准自定义限制，GitHub 把许可证显示为 `Other`（`NOASSERTION`）属于预期现象。数据说明继续单独放在这里，内容不变：

> **Data notice:** MedRadar consumes public-domain FDA openFDA endpoints, ClinicalTrials.gov, and
> (optionally) SEC EDGAR. Those datasets carry their own terms; MedRadar does not redistribute bulk
> source data. Nothing in this project is investment advice.

权威版本的位置见上表：许可证本身看 `LICENSE`；逐源许可策略看
`docs/governance/DATA_LICENSES.yaml`；人读的摘要看 README 的 *Contributing, citation and licence* 一节。
