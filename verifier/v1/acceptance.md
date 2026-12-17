# US MEDTECH DEEP RESEARCH 001-D 验收标准 v1

创建时间：2026-12-17（Asia/Shanghai）

## 交付完整性

1. 在独立分支 `research/us-medtech-001-d` 工作，不修改 `main`，不部署生产环境。
2. `research/us-medtech-001-d/reports/` 包含 R01–R10 共 10 份独立中文 Markdown 与 10 份同名 PDF。
3. 十份主题依次覆盖：Voluson、LOGIQ、SIGNA MR、CT/光子计数、Butterfly 半导体超声、Hologic 乳腺断层、Abbott Alinity、Beckman Coulter 实验室自动化、美国影像 AI 监管与商业化、下一代精准诊断融合。
4. 每份报告正文不少于 6,000 个非空白字符，包含执行摘要、研究方法、技术架构/信号链、产品或监管证据、竞争与壁垒、对科曼的可执行启示、证据缺口；不得用占位符或虚构参数凑篇幅。
5. 每份至少 12 个可点击的行内来源链接；至少 2 个独立来源类型。厂商材料不能是任何比较结论的唯一依据。

## 证据与可追溯性

6. 每份报告有对应 `sources/Rxx.sources.jsonl`，每行含 `source_id`、`title`、`url`、`publisher`、`accessed_at`、`origin`（`medradar` 或 `external`）、`evidence_type`、`supports`；URL 必须为真实 HTTP(S) 地址。
7. 全套报告必须真实读取并引用 MedRadar 生产页面/研究档案；单独保存 `sources/medradar-production-snapshot.json`，记录查询词、URL、抓取时间、命中与缺口。站内没有命中的主题必须写缺口，不能伪造站内证据。
8. FDA 编号、PMID、NCT 号、SEC 文件与财报数字须回到原始记录核对。区分 510(k) clearance、PMA approval、De Novo authorization；不得把产品码级 MAUDE 数量写成单台器械事故率。
9. 明确区分公开事实、基于事实的分析判断、未知/待核。不得推断未公开 BOM、供应商、算法结构或临床性能。
10. 证据冲突时保留口径与日期，不静默取平均或挑选有利数字。

## 图表与 MedRadar 适配

11. 每份至少 2 幅内容相关静态图（技术结构/信号链、研发时间轴或有数据依据的矩阵/图）；图中数字必须有来源。全套图表采用一致、可读的配色与中文字体。
12. `index/research_index.json` 使用 `medradar.research-index.v1`，含 10 条报告记录、主题、公司、路径、来源文件、MedRadar 证据与缺口统计。
13. 提供 `index/MEDRADAR_INGESTION.md` 和机器可读 `index/research_records.jsonl`，保留 subject/title/kind/generated_at/sections/facts_count/gaps_count/evidence_count 等现有研究记录字段，便于后续适配，不直接写生产数据库。
14. 提供至少一个可复用研究自动化工具及使用说明，沉淀本轮高频的 FDA/PMID/来源核验或 MedRadar 证据采集流程。

## PDF 与最终验证

15. PDF 由完整 Markdown 内容转换，中文字体正常，链接可点击，表格/图片不越界，无异常空白页、孤立标题或截断。
16. 每份 PDF 用 `kimi-pdf/scripts/pdf.py inspect` 渲染所有页面并生成联系表；检查所有 `low_content_page`，修复无法解释的版式问题。
17. `python3 verifier/v1/verify.py` 退出码为 0；每次执行的时间、命令、退出码和指标追加到 `verifier/runs/`。
18. 最终回读 GitHub 分支中的文本交付物并核对 SHA；本地 PDF 与最终打包文件核对 SHA-256。生产网站与数据库保持未修改。

本轮为自审，不宣称独立第三方审计。内容仅供研发与竞争情报研究，不构成临床、法规或投资建议。
