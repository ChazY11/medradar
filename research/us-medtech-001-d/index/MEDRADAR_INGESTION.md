# MedRadar 研究索引适配说明

本目录提供候选接入资产，不直接写生产数据库，也不声称已经出现在 medradar.icu。

## 文件契约

- `research_index.json`：`medradar.research-index.v1`，包含 10 份报告的路径、主题、公司、哈希、来源统计、MedRadar 站内档案和缺口。
- `research_records.jsonl`：每行一个候选研究记录，沿用现有研究档案的 `subject / title / kind / generated_at / sections / facts_count / gaps_count / evidence_count` 字段，并增加 `provenance`。
- `../sources/medradar-production-snapshot.json`：真实生产查询与档案快照，用于判断站内已有证据和缺口。
- `../sources/Rxx.sources.jsonl`：每份报告的原始来源，含 `origin=medradar|external`，便于保持血缘。

## 推荐只读预览流程

1. 在测试环境读取 `research_index.json`，校验 10 个 `report_id`、路径和 SHA-256。
2. 将 `research_records.jsonl` 作为外部研究候选展示，不与生产 `research_report` 混写。
3. 逐条解析 `sections`，保留现有 `present / absent / unknown` 状态；本批 `evidence_gaps` 的事实不是产品缺陷。
4. 将 `provenance.medradar_record` 作为站内相关档案链接；若是查询 URL 或缺口，不渲染成“已有产品档案”。
5. PDF 与 Markdown 仅作为研究附件。原始证据仍以 `sources` 中的 FDA、SEC、PubMed、CMS 和 MedRadar URL 为准。

## 与现有研究模块的关系

现有 `research.py` 已按身份、监管、参数、血缘、失效、专利、论文、事件和待答问题组织证据。本批记录是人工深度研究，不应覆盖自动生成的九节记录。推荐新增外部研究关联层，或将其作为经过审核的独立研究合集引用，而不是把长文拆成无法验证的自动事实。

本批提出但尚未实现的字段包括：`version`、`intended_use`、`sample_type`、`comparator`、`software_release`、`evidence_role`、`target_positive_n`、`reader_n`、`follow_up`、`payment_code`。接入前需要数据契约、迁移与测试，不应直接改生产表。

## 验收

- JSON 与 JSONL 可解析，数量为 10。
- 每条记录都有来源文件、MedRadar 相关链接、缺口和至少 12 个行内引用。
- `production_write=false`，分支为 `research/us-medtech-001-d`。
- 不将 R01／R03 的真实站内档案与 R02／R04–R07／R10 的站内缺口混淆。
- 所有 PDF 通过逐页视觉检查，文件哈希与 `research_index.json` 一致。
