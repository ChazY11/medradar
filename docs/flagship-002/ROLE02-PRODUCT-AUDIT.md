# ROLE 02 · 十款旗舰产品数据接入审计（自动生成）

本表由 `medradar/radar/flagship_evidence.py::audit_flagship()` 从已提交旗舰 JSON/研究包实时计算，只反映仓库当前文件，不补空字段。

| 产品 | 身份解析 | 来源(有URL) | 可追溯FDA文件 | 规格 | 研究包 | 媒体 | 未知/冲突/开放项 | 前端可读区块数 |
|---|---|---|---:|---:|---|---:|---|---:|
| 02-MICRA-AV2 | 是(udi_di) | 15 (15) | 6 | 7 | 有 | 9 | 0/0/11 | 11 |
| 03-TRICLIP-G4 | 是(pma_system_anchor) | 6 (6) | 3 | 0 | 有 | 10 | 0/0/4 | 10 |
| 04-EVOQUE | 是(pma_system_anchor) | 9 (9) | 5 | 0 | 有 | 8 | 0/0/6 | 12 |
| 05-VOLUSON-SIGNATURE-20 | 是(alias_exact) | 6 (6) | 3 | 0 | 有 | 10 | 6/2/7 | 8 |
| 06-INTELLIVUE-MX850 | 是(udi_di) | 5 (5) | 0 | 0 | 有 | 9 | 6/1/7 | 8 |
| 07-EVITA-V800 | 是(udi_di) | 8 (8) | 6 | 0 | 有 | 8 | 6/1/6 | 11 |
| 08-HUGO-RAS | 是(alias_exact) | 9 (9) | 2 | 0 | 有 | 6 | 0/0/6 | 5 |
| 09-HARMONIC-1100 | 是(alias_exact) | 8 (8) | 4 | 0 | 有 | 7 | 0/0/8 | 7 |
| 10-MASIMO-ROOT | 是(alias_exact) | 6 (6) | 2 | 0 | 有 | 7 | 6/1/7 | 10 |
| FARAWAVE-01 | 是(udi_di) | 29 (29) | 21 | 15 | 有 | 12 | 10/3/0 | 26 |

## 逐款细节

### 02-MICRA-AV2 — Medtronic Micra AV2 无导线起搏器
- 身份解析：true（udi_di）；查询 00763000078645
- 来源：15 条（带URL 15）；来源类型分布：{"unknown":15}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":3,"engineering_verification":3,"rd_questions":3,"boundaries":4}；媒体资产 9
- 组合层级：2；发布稿：zh=true, en=true
- 官方图片：pending_official_image（资产 0）
- 不确定项：unknowns=0, conflicts=0, open_items=11, status=initial_identity_and_regulatory_anchor; full 20-dim dossier pending
- 前端可读：competitors, coverage_matrix, fda_documents, maude, media_index, original_pdfs, recalls, regulatory, research_package, sources, specifications
- API：/api/radar/flagship?query=00763000078645 · /api/radar/device?query=00763000078645 · page=/flagship

### 03-TRICLIP-G4 — Abbott TriClip G4 经导管三尖瓣缘对缘修复系统
- 身份解析：true（pma_system_anchor）；查询 P230007
- 来源：6 条（带URL 6）；来源类型分布：{"unknown":6}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":2,"engineering_verification":4,"rd_questions":3,"boundaries":6}；媒体资产 10
- 组合层级：2；发布稿：zh=true, en=true
- 官方图片：pending_official_image（资产 0）
- 不确定项：unknowns=0, conflicts=0, open_items=4, status=delivery models and UDI verified; TRILUMINATE SSED clinical results verified; clip implant REF/UDI pending
- 前端可读：clinical_trials, fda_documents, indications, maude, media_index, original_pdfs, recalls, regulatory, research_package, sources
- API：/api/radar/flagship?query=P230007 · /api/radar/device?query=P230007 · page=/flagship

### 04-EVOQUE — Edwards EVOQUE 经导管三尖瓣置换系统
- 身份解析：true（pma_system_anchor）；查询 P230013
- 来源：9 条（带URL 9）；来源类型分布：{"unknown":9}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":2,"engineering_verification":4,"rd_questions":3,"boundaries":4}；媒体资产 8
- 组合层级：2；发布稿：zh=true, en=true
- 官方图片：official_image_url_collected（资产 1）
- 不确定项：unknowns=0, conflicts=0, open_items=6, status=identity, four US sizes, UDI and eIFU verified; initial dossier; 20-dim clinical/postmarket pending
- 前端可读：clinical_trials, coverage_matrix, data_conflicts, fda_documents, indications, maude, media_index, original_pdfs, recalls, regulatory, research_package, sources
- API：/api/radar/flagship?query=P230013 · /api/radar/device?query=P230013 · page=/flagship

### 05-VOLUSON-SIGNATURE-20 — GE HealthCare Voluson Signature 20 妇产超声系统
- 身份解析：true（alias_exact）；查询 Voluson Signature 20
- 来源：6 条（带URL 6）；来源类型分布：{"unknown":6}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":2,"engineering_verification":3,"rd_questions":3,"boundaries":4}；媒体资产 10
- 组合层级：1；发布稿：zh=true, en=true
- 官方图片：official_image_url_collected（资产 1）
- 不确定项：unknowns=6, conflicts=2, open_items=7, status=specific models/UDI and 510k locked; official IFU snippet and procurement snippets recorded; full IFU pending
- 前端可读：conflicts, fda_documents, media_index, original_pdfs, regulatory, research_package, sources, unknowns
- API：/api/radar/flagship?query=Voluson%20Signature%2020 · /api/radar/device?query=Voluson%20Signature%2020 · page=/flagship

### 06-INTELLIVUE-MX850 — Philips IntelliVue MX850 床旁患者监护仪
- 身份解析：true（udi_di）；查询 00884838070790
- 来源：5 条（带URL 5）；来源类型分布：{"unknown":5}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":0,"engineering_verification":3,"rd_questions":3,"boundaries":5}；媒体资产 9
- 组合层级：1；发布稿：zh=true, en=true
- 官方图片：official_image_url_collected（资产 1）
- 不确定项：unknowns=6, conflicts=1, open_items=7, status=specific model/UDI/510k locked; official snippets recorded; full IFU pending
- 前端可读：conflicts, maude, media_index, recalls, regulatory, research_package, sources, unknowns
- API：/api/radar/flagship?query=00884838070790 · /api/radar/device?query=00884838070790 · page=/flagship

### 07-EVITA-V800 — Dräger Evita V800 重症监护呼吸机
- 身份解析：true（udi_di）；查询 04048675542148
- 来源：8 条（带URL 8）；来源类型分布：{"unknown":8}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":2,"engineering_verification":3,"rd_questions":3,"boundaries":4}；媒体资产 8
- 组合层级：1；发布稿：zh=true, en=true
- 官方图片：pending_official_image（资产 0）
- 不确定项：unknowns=6, conflicts=1, open_items=6, status=specific model/UDI/510k locked; official technical-data snippets recorded; full IFU PDF access blocked
- 前端可读：conflicts, coverage_matrix, fda_documents, maude, media_index, original_pdfs, recalls, regulatory, research_package, sources, unknowns
- API：/api/radar/flagship?query=04048675542148 · /api/radar/device?query=04048675542148 · page=/flagship

### 08-HUGO-RAS — Medtronic Hugo RAS 机器人辅助手术系统
- 身份解析：true（alias_exact）；查询 Hugo RAS
- 来源：9 条（带URL 9）；来源类型分布：{"unknown":9}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":2,"engineering_verification":3,"rd_questions":3,"boundaries":5}；媒体资产 6
- 组合层级：3；发布稿：zh=true, en=true
- 官方图片：pending_official_image（资产 0）
- 不确定项：unknowns=0, conflicts=0, open_items=6, status=system components and selected UDI locked; initial system-level dossier; clinical/bench/postmarket pending
- 前端可读：clinical_trials, maude, media_index, research_package, sources
- API：/api/radar/flagship?query=Hugo%20RAS · /api/radar/device?query=Hugo%20RAS · page=/flagship

### 09-HARMONIC-1100 — Ethicon HARMONIC 1100 超声剪
- 身份解析：true（alias_exact）；查询 HARMONIC 1100
- 来源：8 条（带URL 8）；来源类型分布：{"unknown":8}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":1,"engineering_verification":3,"rd_questions":3,"boundaries":5}；媒体资产 7
- 组合层级：3；发布稿：zh=true, en=true
- 官方图片：pending_official_image（资产 0）
- 不确定项：unknowns=0, conflicts=0, open_items=8, status=specific models/UDI and 510k locked; official-page snippets recorded; full IFU pending
- 前端可读：data_conflicts, fda_documents, maude, media_index, original_pdfs, research_package, sources
- API：/api/radar/flagship?query=HARMONIC%201100 · /api/radar/device?query=HARMONIC%201100 · page=/flagship

### 10-MASIMO-ROOT — Masimo Root 多参数患者监护平台
- 身份解析：true（alias_exact）；查询 Root / Root™
- 来源：6 条（带URL 6）；来源类型分布：{"unknown":6}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":1,"engineering_verification":3,"rd_questions":3,"boundaries":5}；媒体资产 7
- 组合层级：3；发布稿：zh=true, en=true
- 官方图片：pending_official_image（资产 0）
- 不确定项：unknowns=6, conflicts=1, open_items=7, status=models/UDI and 510k locked; initial dossier; configuration-specific 20-dim evidence pending
- 前端可读：conflicts, data_conflicts, fda_documents, maude, media_index, original_pdfs, regulatory, research_package, sources, unknowns
- API：/api/radar/flagship?query=Root%20%2F%20Root%E2%84%A2 · /api/radar/device?query=Root%20%2F%20Root%E2%84%A2 · page=/flagship

### FARAWAVE-01 — Boston Scientific FARAWAVE 1.0 脉冲电场消融导管（31 mm）
- 身份解析：true（udi_di）；查询 00191506043148
- 来源：29 条（带URL 29）；来源类型分布：{"founder_seed+automated":6,"founder_seed_manual_pending":1,"new_automated":12,"founder_seed_partial":1,"existing_medradar":1,"manual_web":4,"unknown":4}
- 研究包：{"schema":"flagship-002.research-package.v1","fda_documents":6,"engineering_verification":9,"rd_questions":4,"boundaries":4}；媒体资产 12
- 组合层级：reference；发布稿：zh=true, en=true
- 官方图片：in_use_official（资产 4）
- 不确定项：unknowns=10, conflicts=3, open_items=0, status=—
- 前端可读：bench_tests, clinical_trials, competitor_landscape_notes, competitors, components, components_materials, conflicts, coverage_matrix, data_conflicts, fda_documents, indications, maude, media_index, original_pdfs, patents, publications, recalls, regulatory, regulatory_s007, research_package, sources, specifications, technology_principle, technology_timeline, unknowns, workflow
- API：/api/radar/flagship?query=00191506043148 · /api/radar/device?query=00191506043148 · page=/flagship/farawave-31mm

## 口径冲突已记录

- PORTFOLIO.json 中 FARAWAVE row 的 `maude` 仍为 `not extracted`，与专项档案（broad=5665 / 31mm=862 / udi_exact=21）冲突；以专项为准并保留 `data_conflicts`。

## 口径说明

- 研究包/媒体索引存在性取决于当前仓库文件；未存在不伪造。
- 本审计不包含生产部署状态；生产发布由 ROLE03 负责。
