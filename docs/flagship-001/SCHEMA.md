# MedRadar FLAGSHIP-001 统一Schema（提案 v0.1）

## 目标
让十个高端医疗器械的纵向研究都用同一套机器可读结构与证据口径；本Schema由第一个产品FARAWAVE-01的实测结构抽象而来，其他Agent可直接读取，不需要重复解析Markdown。

## 文件路径
- 结构化机器可读：`docs/data/flagship/<PRODUCT_ID>.json`（受 `DATA_INVENTORY` 管理，source_id=`medradar_derived_artifacts`）
- 中文主报告：`docs/flagship-001/<PRODUCT_ID>/README.md`
- 英文摘要：`docs/flagship-001/<PRODUCT_ID>/en-summary.md`
- 参数与证据表：`docs/flagship-001/<PRODUCT_ID>/parameters-and-evidence.md`
- 来源与覆盖矩阵：`docs/flagship-001/<PRODUCT_ID>/sources.md`

## 顶层字段（schema_version = flagship-001.product.v1）
| 字段 | 类型 | 说明 |
|---|---|---|
| product_id | string | 例如 FLAGSHIP-001-01 |
| generated_at | ISO-8601 | 生成时间 |
| title_zh / title_en | string | 产品中英文标题 |
| identity | object | manufacturer, regulatory_applicant, brand, product_family, specific_model, ref, udi_di, pma, product_code, recall, clinical_trial, source_ids |
| indications | object | original_approval, subsequent_labeling, status（含冲突处理） |
| system_components | array | component, role, source, grade |
| specifications | array | parameter, value, unit, applies_to, condition, source, grade, status |
| components_materials | object | disclosed / unknown / evidence_grade |
| technology_principle | object | generic_principle / product_specific_disclosed / not_disclosed / evidence_grade |
| workflow | string[] | 公开可核实流程 |
| generation_evolution | array | label, relation, evidence, grade, status |
| patent_candidates | array | publication_number, title, assignee, filing_date, publication_date, url, relation_to_product, evidence_grade, status |
| literature | array | pmid, title, journal, authors, relation, grade, source |
| clinical_trials | array | nct, acronym, title, status, enrollment, start, primary_completion, design, arms, primary_safety, primary_effectiveness, limitations, sources |
| regulatory | object | pma_records_count, original_approval, original_decision, key_supplements, qzi_generic, sources |
| premarket_verification | array | category, evidence, grade, status |
| postmarket_maude | object | search, total_at_query, caveat, observed_sample, sources |
| recalls | array | number, cfres_id, res_event_number, firm, product, udi_di, status, event_date_initiated, event_date_posted, reason, root_cause, action, batch_numbers, sources, limits |
| commercial | object | company, verified, not_verified, status |
| competitors | array | competitor, status, evidence_grade |
| china_implications | array | area, advice, basis |
| unknowns | string[] | 公开资料无法获得的条目 |
| conflicts | array | topic, detail（保留冲突） |
| source_origin | object | 现有DB/新增自动/Founder种子/人工来源计数与来源ID |
| sources | array | id, title, url, publisher, type, evidence_grade, note, origin |
| coverage_matrix | array | source, status, result, grade |

## 证据等级与状态
A/B/C/D/E 与 fact/conflict/hypothesis/unknown/candidate 见各报告与 sources.md。数值字段必须同时给出单位、适用型号、测试/适用条件、来源ID与证据等级；无法核实的字段使用 UNKNOWN 或放在 unknowns，不填猜测值。

## 图片资产规范
不复制第三方版权图片进仓库；仅记录链接、原始出处、页码/图号、版权与使用边界；优先引用监管文件中的公共图表。
