# FLAGSHIP-001 数据契约 v1

**契约版本**: `flagship-001.contract.v1`  
**状态**: 第一版，由 ROLE 02（产品情报引擎与数据基础设施）实现并生成真实 FARAWAVE-01 产物；供产业深度 Agent（研究与内容）与 ROLE 03（前端/统一发布）并行消费。  
**跟踪**: `docs/flagship-001/CONTROL.md`（ROLE 03）。  
**生效日期**: 2026-12-19 Asia/Shanghai。  
**兼容**: 旧 `docs/data/flagship/FARAWAVE-01.json`（`flagship-001.product.v1`）保留为产业研究输入；本契约是实体化、可校验、可重复生成的投影。

## 1. 原则

1. **身份先于证据**: 先解析具体产品/变体（31mm vs 35mm、FARAWAVE vs NAV），再采集证据；同名多候选不默认选择，必须由 REF/UDI-DI/明确 variant 约束消歧。
2. **种子与算法分离**: 人工确认身份/别名/负向约束/验收条件放 `config/flagship/<SLUG>.json`；解析、采集、构建、验证算法通用，不含十款产品硬编码或关键词判断。
3. **一切可追溯**: EvidenceClaim 必带来源、证据等级、核验状态、观察时间、匹配方式；数值保留单位、适用型号、条件、出处。
4. **冲突不静默覆盖**: 保留 `conflicts` 与 `conflict_status`；旧 dossier coverage 与实时查询冲突时显式保留，以实时查询为当前覆盖。
5. **无数据 ≠ 未接入 ≠ 失败**: coverage 使用明确枚举，禁止把“没查到”写成“不存在”。
6. **确定性 ID / 幂等重跑**: 稳定 ID；相同输入重复运行不产生重复实体/记录；未变化返回 cached/unchanged。
7. **许可与隐私**: 只提交公开元数据、URL、内容指纹、短证据片段与派生结构化字段；禁止凭据、私密数据、未经授权完整版权资产；图片只记录链接/出处/页码。

## 2. 文件布局

| 角色 | 路径 | 说明 |
|---|---|---|
| 产品种子 | `config/flagship/<SLUG>.json` | 人工确认身份/别名/负向约束/验收门槛；可新增 |
| 研究输入档案（现有） | `docs/data/flagship/<SLUG>.json` | 产业深度 Agent 维护的 v1 聚合档案 |
| DB 只读快照 | `docs/data/flagship/<SLUG>.db-snapshot.json` | 生产 reference_slim/radar.db 只读查询结果（当前 FARAWAVE 样例） |
| 契约产物 | `docs/data/flagship/<SLUG>.contract-v1.json` | 机器可读契约；FARAWAVE-01 已生成 |
| 运行状态 | `docs/data/flagship/runs/<SLUG>.run.json` | 断点/幂等状态、Stage 结果、verify 报告、变更 diff |
| PDF 页级证据 | `docs/data/flagship/<SLUG>.fda-pages.json` | 真实 PDF 页元数据/审计/短规格候选（不含全文） |
| 证据追溯索引 | `docs/data/flagship/<SLUG>.evidence.json` | claim→source→locator/grade/status 与 source→claims |
| 多产品索引 | `docs/data/flagship/index.json` | 产品/验证/质量/候选/seeds 汇总 |
| 数据治理 | `docs/governance/DATA_INVENTORY.yaml` / `DATA_LICENSES.yaml` | 新数据文件同 PR 登记；seed=curated_configuration，docs/data=medradar_derived_artifacts |
| 工程状态 | `docs/flagship-001/ENGINEERING-STATUS.md` | 盘点、能力/缺口、资源影响、下一步 |

## 3. 顶层信封

```json
{
  "contract_version": "flagship-001.contract.v1",
  "generated_at": "ISO-8601 UTC",
  "product_id": "FLAGSHIP-001-01", "slug": "farawave-01",
  "title_zh": "...", "title_en": "...",
  "seed": {"file": "config/flagship/FARAWAVE-01.json", "seed_version": "flagship-001.seed.v1"},
  "identity": {"target_variant_id": "...", "product_id": "...", "family_id": "...", "system_id": "...", "manufacturer_id": "...", "company_id": "...", "ref": "...", "udi_di": "...", "pma": "...", "product_code": "..."},
  "resolution": {"status": "resolved|ambiguous|not_found|incomplete", "selected": {}, "candidates": [], "anchors": [], "requires_disambiguation": false, "reason": "..."},
  "entities": {"Manufacturer": [], "Company": [], "...": []},
  "claims": [], "relationships": [], "coverage_matrix": [],
  "automation_summary": {"sources": {}, "claims": {}, "coverage": {}, "entity_types": {}},
  "unknowns": [], "conflicts": [], "source_origin": {}
}
```

**FARAWAVE-01 实测**: 129 实体、44 EvidenceClaim、50 Relationship、23 coverage；离线快照构建约 0.13s。完整产物：`docs/data/flagship/FARAWAVE-01.contract-v1.json`。

## 4. 实体目录（Founder 24 类）

每条实体必须有 `id`、`type`、`source_ids`、`observed_at`、`automation_origin`（适用时）。EvidenceClaim 与 Relationship 的权威集合为顶层 `claims[]` / `relationships[]`（不重复拷贝）；其余实体在 `entities` 列出，空列表表示当前无证据，不丢类型。

| 实体 | 关键字段 | 当前 FARAWAVE 示例 |
|---|---|---|
| Manufacturer | canonical_name, aliases | Boston Scientific Corporation |
| Company | canonical_name, parent_company_id, regulatory_applicant | Farapulse, Inc. (parent=BSC) |
| ProductFamily | name, manufacturer_id, system_id | FARAWAVE 1.0；NAV 独立 family |
| Product | name, family_id, role, system_id | 代际或 system 角色 |
| ProductVariant | product_id, family_id, label, size_mm, ref, udi_di, is_target, variant_scope | target=31mm M004PF41M401；NAV 独立且 is_target=false |
| DeviceIdentifier | identifier_type, value, issuing_authority, belongs_to_variant_id | ref/udi_di/pma/product_code/recall_number/nct |
| RegulatorySubmission | submission_number, supplement_number, applicant, trade_name, decision_date, decision_code, scope | PMA P230030 原始+27 补充（system scope） |
| TechnicalSpecification | parameter, value, unit, applies_to, condition, evidence_grade, status | 15 条规格，保留单位/型号/条件 |
| Component | name, role, evidence_grade | 6 个组件（FARASTAR、FARADRIVE 等） |
| Material | name, cas_number, disclosed_as | cobalt CAS 7440-48-4；完整 BOM 未知 |
| VerificationTest | category, evidence, evidence_grade, status | 3 项 premarket 验证类别 |
| ClinicalTrial | nct, acronym, title, status, enrollment, design, arms, limitations, scope | ADVENT NCT04612244（系统级） |
| Publication | pmid, title, journal, authors, relation, evidence_grade | PubMed 40412875 |
| Patent | publication_number, title, assignee, filing_date, url, adoption_status, full_text_status | WO2018201037A1 candidate_only |
| AdverseEvent | 个体病例字段（当前为空） | 未导入个体 MDR；MAUDE 以聚合 claim + 边界记录 |
| Recall | number, cfres_id, product, udi_di, dates, reason, batches, status | Z-2278-2025 |
| SafetyNotice | event_id, title, source_id, event_date, first_detected_at | 2 条 BfArM FARAWAVE 安全通告 |
| ProductImage | 图片 URL/出处/页码/许可（当前为空） | 不复制版权图；当前无合规入库图片 |
| SourceDocument | title, url, publisher, source_type, evidence_grade, note, automation_origin, accessed_at | 27 个来源（S01–S22 + SRC-SEED + DB-FDA-7 等） |
| EvidenceClaim | 见 `5 | 顶层 claims，共 41 |
| Relationship | 见 `6 | 顶层 relationships，共 50 |
| ResearchQuestion | question, status, priority, basis | 8 个开放问题 |
| ResearchReport | title, language, source_path, generated_at, coverage, source_ids | 指向现有中文报告/档案 |
| ResearchRun | stages, inputs, idempotency_key, resume_token, entity_counts | 可断点/幂等运行记录 |

## 5. EvidenceClaim 必需字段

```json
{
  "claim_id": "claim:<stable-hash>",
  "subject_id": "entity id",
  "claim_type": "technical_specification | indication_original_approval | indication_subsequent_labeling | pma_record_count | premarket_verification | clinical_primary_safety | clinical_primary_effectiveness | postmarket_maude_brand_count | postmarket_maude_31mm_analysis_count | recall_reason | safety_notice | generation_evolution | technology_principle_generic | technology_not_disclosed | ...",
  "value": "原始/结构化值", "normalized_value": "标准化值",
  "unit": "mm | French | cm | reports | records | null",
  "conditions": "适用型号、条件、口径/限制",
  "source_id": "S01.. / SRC-SEED / null", "source_ids": [], "source_url": "URL|null",
  "page_or_section": "页码/章节|null",
  "evidence_excerpt": "短证据片段 <=800 字符",
  "match_method": "ref_seed_exact | reference_snapshot_query | dossier_specification_extraction | ...",
  "evidence_grade": "A|B|C|D|E", "verification_status": "confirmed|supported|candidate|conflict|unknown",
  "observed_at": "ISO-8601 UTC", "conflict_status": "none|resolved|unresolved",
  "automation_origin": "AUTO_EXISTING|AUTO_NEW|AGENT_RESEARCH|MANUAL_VERIFIED|UNKNOWN",
  "source_table": "reference_slim.pma_approval 等|null"
}
```

**证据等级**: A=具体型号原始/官方文件直接确认；B=准确型号或明确适用产品的可靠直接证据；C=同系列/同平台/系统级或厂商自述；D=媒体/行业背景；E=候选/无法核实。  
**核验状态**: confirmed（官方标识/字段/原始文件确认）；supported（可靠直接/系统级但非完整确认）；candidate（候选，不可升级为已采用）；conflict（冲突保留）；unknown（未知，不猜测）。  
**冲突**: 保留各方 claim 与 `conflicts[]`；S007 标签扩展已由原始文件解决标 resolved；SSED 页脚编号 OCR 不一致仍保留待人工核 PDF。

## 6. Relationship 与边界

字段：`id, subject_id, predicate, object_id, scope, source_ids, evidence_grade, verification_status, evidence_claim_ids, note`。  
Predicate：`manufactured_by, belongs_to_family, variant_of, part_of_system, compatible_with, regulated_under, predicate_of, successor_of, tested_in, studied_in, subject_of_recall, reported_in, candidate_patent, confirmed_patent, has_component, has_material, has_identifier, owned_by, related_variant`。

1. **监管对照 vs 真实代际**: `regulated_under` 不写成 `successor_of`；P230030 对 31mm 标 `scope=system`，不唯一锁定 31mm。
2. **同公司专利 vs 产品应用专利**: 未确认前只建 `candidate_patent`，禁建 `confirmed_patent`；WO2018201037A1 当前 candidate。
3. **product code vs 具体产品**: QZI 是分类码，覆盖多产品/变体；只有精确 REF/UDI-DI 才进入 target variant。
4. **系统级临床 vs 单型号结果**: ADVENT 系统级；`studied_in` 标 `scope=system`，不可归因 31mm 单型号。
5. **配套设备 vs 目标设备**: FARASTAR/连接线/FARADRIVE/记录模块以 `compatible_with`/`has_component` 关联；FARAWAVE NAV 用 `related_variant` + 独立 family/product/variant，不合并。
6. **不良事件 vs 因果**: MAUDE 仅聚合计数 claim，注明口径边界（非故障率、无分母、不能推断因果）；未导入个体报告前 AdverseEvent 为空。
7. 递归可追溯：target 的 variant/product/family/system、标识、召回、试验、专利、文献、组件、材料均可从 subject_id 反查。

## 7. Coverage / 自动化口径

`coverage_matrix[]` 字段：`{source, status, result_count, result_summary, last_updated, error_reason, automation_origin}`。  
状态枚举：found（已接入选回数据）、no_data（已查无匹配，不等于不存在）、not_connected（未接入/未配置）、inaccessible（访问失败/反爬/503/403）、failed（异常）。  
**FARAWAVE 当前 18 行**: found 12 / no_data 2 / not_connected 4 / inaccessible 1 / failed 0。关键 found：udi_device 6、pma_approval 27、trial 1、fda_document 1（SSED 40 页）、radar events 4、research_report 57、existing_dossier 18 来源。旧 dossier “reference_slim 无直接命中”与实际查询冲突，已在 `conflicts` 显式保留为 superseded，当前以实时查询为准。

**自动化分类映射**: Founder 六类 → 五枚举：AUTO_EXISTING（现有 DB/radar/只读快照）、AUTO_NEW（本专项新增自动采集/解析）、AGENT_RESEARCH（Agent 补充或档案映射结论）、MANUAL_VERIFIED（人工确认/种子/修正）、UNKNOWN（来源不明；保留 Founder UNKNOWN 含义）。  
`automation_summary` 自动统计。当前 sources 19（AUTO_EXISTING 1 / AUTO_NEW 15 / AGENT_RESEARCH 0 / MANUAL_VERIFIED 3 / UNKNOWN 0）；claims 41（AUTO_EXISTING 4 / AUTO_NEW 29 / AGENT_RESEARCH 8 / MANUAL_VERIFIED 0 / UNKNOWN 0）。这些是来源/结论条数统计，不是完整度评分；人工判断贯穿分级和冲突处理。

## 8. Seed 规范

```json
{
  "seed_version": "flagship-001.seed.v1", "slug": "FARAWAVE-01", "product_id": "FLAGSHIP-001-01",
  "aliases": {"zh": [], "en": []},
  "identity": {"manufacturer": "...", "company": "...", "brand": "...", "family": "...", "product": "...", "variant_label": "31 mm", "size_mm": 31, "ref": "...", "udi_di": "...", "pma": "...", "product_code": "...", "recall_numbers": [], "clinical_trials": [], "system": "..."},
  "negative_terms": ["NAV", "FARAWAVE NAV", "FARASTAR", "FARADRIVE"],
  "other_observed_variants": [{"ref": "...", "udi_di": "...", "reason": "..."}],
  "acceptance": {"required_identifiers": {}, "forbidden_target_variant_terms": ["NAV"], "required_trials": [], "required_recalls": [], "required_relations": [], "system_scope_predicates": ["regulated_under", "studied_in"], "candidate_patent_predicate": "candidate_patent", "min_claims": 8, "required_spec_units": true},
  "sources": ["..."], "notes": "..."
}
```

只放已确认身份锚点/别名/负向约束/验收条件；新 seed 放入目录即可被 list/resolve/refresh 发现，算法无需改动。当前已配置 FARAWAVE-01；其余九款待身份核实后新增（见 CANDIDATES-02-10.md）。

## 9. 流水线与 CLI

```bash
python -m medradar flagship list
python -m medradar flagship resolve --query "FARAWAVE" --seed FARAWAVE-01 --reference-db /srv/medradar/reference_slim.db
python -m medradar flagship resolve --query "M004PF41M401" --seed FARAWAVE-01
python -m medradar flagship collect --product FARAWAVE-01
python -m medradar flagship build   --product FARAWAVE-01
python -m medradar flagship verify  --product FARAWAVE-01 --contract docs/data/flagship/FARAWAVE-01.contract-v1.json
python -m medradar flagship refresh --product FARAWAVE-01 [--force] [--reference-db PATH] [--radar-db PATH] [--reference-snapshot PATH] [--dossier PATH]
```

阶段：resolve → collect（reference_slim/radar/snapshot/dossier，逐来源状态）→ build → verify（schema + seed 验收 + 可选幂等 hash）。  
状态文件 `docs/data/flagship/runs/<SLUG>.run.json` 含 `input_fingerprint`、`content_hash`、`resume_token`、stages；同输入同产物返回 unchanged/cached 不重写；force 重跑内容 hash 不变不产生重复记录。

## 10. 验收门槛映射（Founder 12 条）

| # | 门槛 | 实现 | 当前 |
|---|---|---|---|
| 1 | 精确识别 REF 与 UDI | DeviceIdentifier + exact_identifiers | ✅ M004PF41M401 / 00191506043148 |
| 2 | 31mm 与 35mm 不混淆 | seed size_mm=31 + 负向词 + 显式尺寸约束 + target_variant_not_nav_or_wrong_size | ✅ 35mm 不选目标；不编造 35mm REF |
| 3 | FARAWAVE 与 NAV 不合并 | seed 负向词 + 品牌分离 + NAV 独立 family/product/variant + related_variant | ✅ 6 变体仅 1 个 target；NAV 2 个独立 |
| 4 | P230030 系统范围 | RegulatorySubmission 27 + regulated_under scope=system + pma_system_scope | ✅ |
| 5 | 官方说明书/技术审评文件 | SourceDocument + official_document_sources（以 seed.pma 驱动，无硬编码） | ✅ SSED/IFU/S007 原件；快照 SSED 40 页 |
| 6 | 真实规格 + 原件 | TechnicalSpecification + claims + technical_specs_with_units | ✅ 15 specs / 7 带单位；页码仍为缺口（page_or_section 多为 null） |
| 7 | ADVENT 系统级 | ClinicalTrial + studied_in scope=system + trial_and_system_scope | ✅ NCT04612244 系统级 |
| 8 | 召回 | Recall + subject_of_recall scope=variant + recall_exact | ✅ Z-2278-2025 |
| 9 | 候选专利不误称采用 | adoption_status=candidate_only + candidate_patent + patent_candidate_only | ✅ WO2018201037A1 candidate，无 confirmed_patent |
| 10 | MAUDE 依据与边界 | 5665 宽口径 + 862 31MM 分析 claims + boundary 检查 | ✅ |
| 11 | 重复运行不重复 | stable IDs + stable_hash + cached + 幂等测试 | ✅ cached；force hash 不变 |
| 12 | 未配置产品进流水线 | 通用 seed/算法/契约 + 合成器械回归测试 tests/test_flagship_engine.py | ✅ 合成 ACME WIDGET（20/30mm、NAV、P999001、NCT99999999）通过 |

FARAWAVE verify：passed=true，13/13 checks（`docs/data/flagship/runs/FARAWAVE-01.run.json`）。缺口：官方原文逐页页码引用尚未全部填入 page_or_section，不以通过验收掩盖。

## 11. 最小真实数据样例（节选，非占位）

来源：`docs/data/flagship/FARAWAVE-01.contract-v1.json`（真实产物；输入为最新 dossier、DB 快照、seed）。

```json
{
  "contract_version": "flagship-001.contract.v1", "product_id": "FLAGSHIP-001-01", "slug": "farawave-01",
  "identity": {"target_variant_id": "variant:farawave-01", "family_id": "family:farawave-01", "system_id": "product:system:farapulse-pulsed-field-ablation-system", "manufacturer_id": "manufacturer:boston-scientific-corporation", "company_id": "company:farapulse-inc", "ref": "M004PF41M401", "udi_di": "00191506043148", "pma": "P230030", "product_code": "QZI"},
  "resolution": {"status": "resolved", "selected": {"ref": "M004PF41M401", "udi_di": "00191506043148", "variant_scope": "target"}, "requires_disambiguation": false},
  "entities": {
    "Manufacturer": [{"id": "manufacturer:boston-scientific-corporation", "type": "Manufacturer", "canonical_name": "Boston Scientific Corporation", "automation_origin": "MANUAL_VERIFIED"}],
    "Company": [{"id": "company:farapulse-inc", "type": "Company", "canonical_name": "Farapulse, Inc.", "parent_company_id": "manufacturer:boston-scientific-corporation", "regulatory_applicant": true}],
    "ProductVariant": [{"id": "variant:farawave-01", "type": "ProductVariant", "label": "31 mm", "size_mm": 31, "ref": "M004PF41M401", "udi_di": "00191506043148", "is_target": true, "variant_scope": "target"}, {"id": "variant:ref:M004PF41M411", "type": "ProductVariant", "ref": "M004PF41M411", "udi_di": "00191506043193", "brand_name": "FARAWAVE™ NAV", "is_target": false, "variant_scope": "nav_variant"}],
    "RegulatorySubmission": [{"id": "submission:P230030:ORIGINAL", "type": "RegulatorySubmission", "submission_number": "P230030", "applicant": "Farapulse, Inc.", "decision_date": "2024-01-30", "decision_code": "APPR", "scope": "system", "automation_origin": "AUTO_EXISTING"}],
    "TechnicalSpecification": [{"id": "spec:...hash...", "type": "TechnicalSpecification", "parameter": "导管轴外径", "value": "12F", "unit": "French", "applies_to": "FARAWAVE catheter (31/35 mm)", "condition": "IFU/product page", "evidence_grade": "A"}],
    "Recall": [{"id": "recall:Z-2278-2025", "type": "Recall", "number": "Z-2278-2025", "udi_di": "00191506043148"}],
    "Patent": [{"id": "patent:WO2018201037A1", "type": "Patent", "publication_number": "WO2018201037A1", "assignee": "Farapulse, Inc.", "adoption_status": "candidate_only", "evidence_grade": "E"}],
    "SourceDocument": [{"id": "S04", "type": "SourceDocument", "title": "FDA SSED — P230030B.pdf", "url": "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230030B.pdf", "publisher": "FDA", "source_type": "premarket_technical_file", "evidence_grade": "A"}, {"id": "S15", "type": "SourceDocument", "title": "FDA P230030/S007 approval letter (P230030S007A.pdf)", "publisher": "FDA", "source_type": "pma_supplement_approval_letter", "evidence_grade": "A"}]
  },
  "claims": [
    {"claim_id": "claim:...", "subject_id": "spec:...", "claim_type": "technical_specification", "value": "12F", "unit": "French", "conditions": "applies_to=FARAWAVE catheter (31/35 mm); condition=IFU/product page", "source_id": "S05", "source_ids": ["S01","S05"], "evidence_grade": "A", "verification_status": "confirmed", "observed_at": "2026-12-19T06:xx:xxZ", "conflict_status": "none", "automation_origin": "AUTO_NEW"},
    {"claim_id": "claim:...", "subject_id": "variant:farawave-01", "claim_type": "indication_subsequent_labeling", "value": "S007 approved 2025-07-03: FARAWAVE and FARAWAVE NAV catheters indicated for ... persistent AF (episode duration <1 year)", "conditions": "resolved by primary S007 documents", "source_id": "S15", "evidence_grade": "A", "verification_status": "confirmed", "conflict_status": "resolved", "automation_origin": "AUTO_NEW"},
    {"claim_id": "claim:...", "subject_id": "variant:farawave-01", "claim_type": "postmarket_maude_31mm_analysis_count", "value": 862, "unit": "reports", "conditions": "query_brand=FARAWAVE PULSED FIELD ABLATION CATHETER, 31MM; report-level exact brand-string filter; still not a failure rate/denominator", "source_id": "S18", "evidence_grade": "B", "verification_status": "supported", "automation_origin": "AUTO_NEW"}
  ],
  "relationships": [
    {"id": "rel:...", "subject_id": "variant:farawave-01", "predicate": "variant_of", "object_id": "product:farawave-01", "scope": "variant", "verification_status": "confirmed"},
    {"id": "rel:...", "subject_id": "variant:farawave-01", "predicate": "regulated_under", "object_id": "submission:P230030:ORIGINAL", "scope": "system", "verification_status": "supported"},
    {"id": "rel:...", "subject_id": "variant:farawave-01", "predicate": "studied_in", "object_id": "trial:NCT04612244", "scope": "system", "verification_status": "supported"},
    {"id": "rel:...", "subject_id": "variant:farawave-01", "predicate": "subject_of_recall", "object_id": "recall:Z-2278-2025", "scope": "variant", "verification_status": "confirmed"},
    {"id": "rel:...", "subject_id": "variant:farawave-01", "predicate": "candidate_patent", "object_id": "patent:WO2018201037A1", "scope": "candidate", "verification_status": "candidate"}
  ],
  "coverage_matrix": [
    {"source": "reference_slim.udi_device", "status": "found", "result_count": 6, "automation_origin": "AUTO_EXISTING"},
    {"source": "reference_slim.pma_approval", "status": "found", "result_count": 27, "automation_origin": "AUTO_EXISTING"},
    {"source": "reference_slim.fda_document", "status": "found", "result_count": 1, "automation_origin": "AUTO_EXISTING"},
    {"source": "radar.db.intel_event", "status": "found", "result_count": 4, "automation_origin": "AUTO_EXISTING"},
    {"source": "reference_slim.maude_failure_index", "status": "no_data", "result_count": 0, "note": "failure index lookup only; zero is not proof of absence"}
  ]
}
```

## 12. 版本策略与已知缺口

- v1；schema-breaking 变更升 `contract_version` 并记录迁移；消费者校验版本。
- 旧 `flagship-001.product.v1` 由产业深度 Agent 维护；引擎只读不覆盖；新结论先入 dossier 再重建契约。
- 新核实产品只新增 seed 即可进入流水线；算法/页面禁止硬编码产品名、尺寸、PMA、关键词。
- 已知缺口：`page_or_section` 未逐条页码化；OCR 置信度/复核状态字段未启用；个体 AdverseEvent 未导入；ProductImage 为空；其余九款 seed 未核实；完整 PDF/表格自动解析及外部源自动抓取待建设。


## 13. v1.1 增量（Round 11–31，向后兼容）

### 新增顶层字段
- `data_quality.section_audit`：reference_slim `fda_document_section` 审计；FARAWAVE 4 章节全部隔离（3 PMA mismatch + 1 空正文）。
- `data_quality.pdf_audit`：真实 FDA PDF 页级审计摘要（P230030B 40 页页脚 P240030 冲突；P230030C IFU 65 页干净）。
- `quality_summary`：claims 来源/验证/等级/页码覆盖率、coverage 状态、章节隔离与缺口。

### 新增 claim 类型 / 证据边界
- `fda_document_inventory`：官方 FDA 文档元数据（pages/text_chars/sha256），对应 SourceDocument `DB-FDA-<document_id>`。
- `fda_pdf_spec_candidate`：从真实 PDF 按通用数值+单位正则抽取的页级候选（60 条；`C`、`candidate`、`heuristic_unreviewed`，需人工复核；SSED 文档冲突保留为 `unresolved_document_footer_pma_conflict`）。
- `competitor_landscape`：竞品映射（Product role=competitor + `competes_with`），不得当作头对头临床结论。
- 页码引用匹配：`citation_match_method=pdf_spec_candidate_value_unit_match`；F↔French 等单位归一；优先干净 IFU 页；仅值+单位匹配且页面数≤6 时填 `page_or_section`。

### 新增谓词
- `competes_with`（market scope，竞品关系）。

### 新增 CLI（均通用，配置驱动）
`quality` / `index` / `diff` / `discover` / `snapshot` / `pdf-extract` / `validate-seeds` / `evidence` / `candidates` / `scan-candidates` / `draft-seeds` / `promote-seed`。

### 候选/草稿 seed 流程
- `config/flagship/candidates.json`：九款候选查询配置 + 真实扫描状态（3 款锚点可建草稿：Micra AV2 / MX850 / Evita V800；其余待核实）。
- `config/flagship/drafts/*.json`：automated anchors + pending industry confirmation；`promote-seed` 必须 `--confirm --by` 才生成正式 seed，不自动提升。

### 当前实测覆盖（FARAWAVE-01）
- coverage 24 行：found 13 / no_data 6 / not_connected 4 / inaccessible 1；新增 premarket/510k/论文链接（均 no_data，0 命中不猜测）。
- claims 104：A 24 / B 13 / C 63 / E 4；candidate 61；with_page_or_section 64/104；auto_sourced_ratio 0.904（candidate 未当已确认事实）。
- 已知缺口：PDF 候选仍为 heuristic/unreviewed；SSED 页脚冲突保留；其余九款身份/研究尚未完成；MAUDE 个体/召回/海外通告/专利全文/学术库自动采集与 OCR 引擎仍待建设；page_or_section 仍有 40 条未定位。


## 14. v1.2 增量（Round 51–55，向后兼容）

- `TechnicalSpecification.parameter_group`：由 `config/flagship/spec_schemas.json` 的设备类型参数 schema 分类（导管/无铅起搏/超声/监护/呼吸机/手术机器人/外科能量/瓣膜）；seeds 增 `device_type`。
- 新增 `flagship report`（Markdown 摘要，仅重述契约）与 `flagship ui`（紧凑前端 JSON：规格/试验/召回/专利/竞品/问题/来源/质量）；产物为 `*.summary.md`、`*.ui.json`。
- validate_contract 增强：relationship.evidence_claim_ids 与 claim.source_id/source_ids 必须引用存在的实体；未知引用报错。
- MICRA MAUDE 索引分布 claim（`maude_index_event_type_distribution`）：Malfunction 26 / Injury 18 / Death 9（合计 53，全部 2026；宽口径 brand 级，非 AV2-specific，非故障率/非因果）。
- 当前 MICRA：284 实体 / 28 claims / 37 rel / 19 coverage / 8 sources；FARAWAVE：131/105/52/24/29；verify 均 14/14；tests 17+。
