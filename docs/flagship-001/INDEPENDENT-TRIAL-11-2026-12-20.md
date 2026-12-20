# 独立第 11 个真实医疗器械自动研究试运行（2026-12-20）

## 选择

- 器械：**Boston Scientific WATCHMAN FLX 左心耳封堵器**
- 精确变体：REF **M635WU50350** / UDI-DI **08714729860525**
- 监管锚点：PMA **P130013** / 产品码 **NGV**
- 不在现有 10 个旗舰产品中；未发布公网页面，使用临时种子与 `/tmp` 输出完成独立试运行。

## 运行证据（生产服务器 tc，只读参考库/雷达库）

- Seed：`/tmp/WATCHMAN-FLX-11.json`（临时，不进入仓库公网种子）
- PMA 官方文件：`https://www.accessdata.fda.gov/cdrh_docs/pdf13/P130013B.pdf`，实测 HTTP 200，application/pdf，1,002,936 bytes；仅提供来源元数据，不在本轮抓取全文/页码。
- 命令：`python -m medradar.flagship.cli build --product /tmp/WATCHMAN-FLX-11.json --reference-db /srv/medradar/reference_slim.db --radar-db /srv/medradar/data/radar/radar.db --reference-snapshot /tmp/watchman11-snapshot.json --dossier /tmp/watchman11-dossier.json --out /tmp/watchman11-contract.json --state /tmp/watchman11-state.json --force`

## 结果

- 阶段：resolve → ok（选中 `variant:ref:M635WU50350`，候选 1）
- collect → ok（coverage_rows 12）
- build → ok（合约 pipeline 输出）
- verify → **passed 14/14**，0 失败
- 合约：实体 **211**、claims **25**、relationships **91**、sources **2**、coverage **12**（7 found / 5 no_data）
- 主要实体：Product 2、ProductFamily 1、ProductVariant 31、DeviceIdentifier 64、RegulatorySubmission 85、Publication 20、SafetyNotice 2、SourceDocument 2、ResearchReport 1
- 关键实体缺口：ClinicalTrial 0、TechnicalSpecification 0、Patent 0、Recall 0、AdverseEvent 0、ProductImage 0

## 预览输出

- `/tmp/watchman11-ui.json`（14,867 bytes）
- `/tmp/watchman11-report.md`（3,597 bytes，3,342 chars）

## 结论与限制

- 独立真实器械可从身份解析、证据采集、合约构建、验证到 UI/Markdown 预览跑通，未依赖现有 10 个旗舰特写。
- 本试运行未生成 ProductImage / TechnicalSpecification / ClinicalTrial / Patent 关联；这些是后续真实数据补证任务，不视为已完成。
- 临时种子和输出未写入公网数据，不改变 10 个旗舰页面与生产公开范围。
