# MedRadar 研究索引适配说明

本目录为 US-MEDTECH-001-E 的候选只读接入资产，不直接写生产数据库，也不表示报告已经出现在 medradar.icu。

- `manifest.json`：十份报告的路径、标题、主题、哈希、字数、PDF 页数、来源、关键数据与信号统计。
- `research_records.jsonl`：每行一个外部研究候选，保留原始 Markdown/PDF/CSV 路径，不覆盖自动研究档案。
- 接入前应在测试环境校验 10 个 `report_id`、全部文件存在性和 SHA-256；来源仍回到 FDA、SEC、公司公告、临床与专利原文。
- 分析师评分、条件成功区间与公司估计必须保留 `analyst_rubric`、`company_estimate` 或对应置信度，不得转换成自动事实。
- `production_write=false`，分支为 `research/us-medtech-001-e`。接入需另行审核数据契约，不修改生产表、不触发 research-refresh。
