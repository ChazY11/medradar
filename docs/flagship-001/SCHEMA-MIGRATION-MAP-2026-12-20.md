# SCHEMA 迁移映射（2026-12-20）

基于证据门 W002/W003 与最新 research-package 机械生成，供 ROLE02 评估主档向 SCHEMA v0.1 28 节迁移。

原则：
- 仅在 research-package 中存在对应键的缺失区块列为“可迁移候选”；仍需按字段口径/来源/等级审查后填入，不可机械复制全文。
- research-package 中不存在的缺失区块保持缺失/unknown，不补造。
- 扩展顶层键可能被现有页面/消费者使用，迁移前不得删除；需 ROLE02/ROLE03 先确认消费者与映射。

| 产品 | 当前覆盖 | 缺失区块 | 已在 research-package 的候选 | 不在 rp 的缺失区块 | 扩展顶层键 |
|---|---:|---|---|---|---|
| 02-MICRA-AV2 | 13/28 | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, china_implications, unknowns, conflicts, source_origin | unknowns, conflicts | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, china_implications, source_origin | clinical_evidence_status, clinical_trial_candidates, comparison_doc, indications_partial, media_index_ref, open_items, postmarket, research_package_ref, schema_normalization, status, udi |
| 03-TRICLIP-G4 | 12/28 | system_components, specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, premarket_verification, commercial, competitors, china_implications, unknowns, conflicts, source_origin, coverage_matrix | unknowns, conflicts | system_components, specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, premarket_verification, commercial, competitors, china_implications, source_origin, coverage_matrix | competitive_landscape, device_description, media_index_ref, open_items, postmarket, research_package_ref, schema_normalization, status |
| 04-EVOQUE | 14/28 | specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, premarket_verification, commercial, competitors, china_implications, unknowns, conflicts, source_origin | unknowns, conflicts | specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, premarket_verification, commercial, competitors, china_implications, source_origin | competitive_landscape, contraindications, device_description, media_index_ref, open_items, postmarket, research_package_ref, schema_normalization, size_table, status |
| 05-VOLUSON-SIGNATURE-20 | 13/28 | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, competitors, china_implications, source_origin, coverage_matrix | — | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, competitors, china_implications, source_origin, coverage_matrix | media_index_ref, open_items, postmarket, research_package_ref, schema_normalization, status |
| 06-INTELLIVUE-MX850 | 13/28 | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, competitors, china_implications, source_origin, coverage_matrix | — | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, competitors, china_implications, source_origin, coverage_matrix | device_description_udi, media_index_ref, open_items, postmarket, research_package_ref, schema_normalization, status |
| 07-EVITA-V800 | 14/28 | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, competitors, china_implications, source_origin | — | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, competitors, china_implications, source_origin | media_index_ref, open_items, postmarket, research_package_ref, schema_normalization, specifications_verified_from_ifu, status |
| 08-HUGO-RAS | 11/28 | indications, system_components, specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, regulatory, premarket_verification, commercial, china_implications, unknowns, conflicts, source_origin, coverage_matrix | unknowns, conflicts | indications, system_components, specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, regulatory, premarket_verification, commercial, china_implications, source_origin, coverage_matrix | comparison_doc, media_index_ref, open_items, postmarket, research_package_ref, schema_normalization, status |
| 09-HARMONIC-1100 | 10/28 | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, regulatory, premarket_verification, commercial, competitors, china_implications, unknowns, conflicts, source_origin, coverage_matrix | unknowns, conflicts | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, regulatory, premarket_verification, commercial, competitors, china_implications, source_origin, coverage_matrix | contraindications, intended_use, media_index_ref, open_items, postmarket, research_package_ref, schema_normalization, separate_product_warning, status |
| 10-MASIMO-ROOT | 12/28 | indications, system_components, specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, competitors, china_implications, source_origin, coverage_matrix | — | indications, system_components, specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, commercial, competitors, china_implications, source_origin, coverage_matrix | media_index_ref, open_items, open_items_note, postmarket, research_package_ref, schema_normalization, status |
| FARAWAVE-01 | 28/28 | — | — | — | advantage_af_age_boundary, competitive_landscape, ifu_label_extract, pma_number_conflict_resolution, regulatory_s007, s007_label_comparison, s007_precautions_diff, s007_warning_diff, schema_normalization, sheath_caliber |

## 汇总
- 有 W002 缺失的产品：9；缺失区块总计：140；其中 research-package 已有同名键的候选区块：10。
- 有 W003 扩展键的产品：10；扩展顶层键总计：82（FARAWAVE 28/28 但仍有扩展键）。
- 机器可读映射另存：`docs/data/flagship-migration/FLAGSHIP-002.schema-migration-map-v1.json`。

## 说明与边界
- 本表仅为迁移评估输入；不改变现有主档、不减少警告本身。
- 迁移前需逐个区块审查字段结构、来源与证据等级，特别是 postmarket/recalls/MAUDE 的品牌层与报告数边界；不得把 rp 中的未取得/planned 内容伪装为已完成证据。
- 现有扩展键与当前前端消费者关系需由 ROLE02/ROLE03 确认后再迁移或重命名；不建议为消除警告而删除字段。

## 语义迁移候选（2026-12-20 增补）

以下为字段级语义候选，不等同于可直接复制；`direct` 仅表示同名/同概念，`partial` 表示只覆盖该 SCHEMA 区块的一部分，仍需补全与审查。

### 02-MICRA-AV2（10 个语义候选区块）

- **indications**：research_package.indication_fragment (partial)；main_extra.indications_partial (partial)
- **system_components**：research_package.components (partial)
- **technology_principle**：research_package.technical_intro_zh (partial)
- **generation_evolution**：research_package.technology_timeline (partial)
- **patent_candidates**：research_package.patents (partial)
- **literature**：research_package.publications (partial)
- **clinical_trials**：research_package.clinical_evidence (partial)
- **premarket_verification**：research_package.engineering_verification (partial)；research_package.fda_documents (partial)
- **unknowns**：research_package.unknowns (direct)；main_extra.open_items (partial)
- **conflicts**：research_package.conflicts (direct)
- 无语义候选：components_materials, workflow, commercial, china_implications, source_origin

### 03-TRICLIP-G4（10 个语义候选区块）

- **system_components**：research_package.components (partial)
- **specifications**：research_package.key_parameters (partial)
- **technology_principle**：research_package.technical_intro_zh (partial)
- **generation_evolution**：research_package.technology_timeline (partial)
- **patent_candidates**：research_package.patents (partial)
- **literature**：research_package.publications (partial)
- **premarket_verification**：research_package.engineering_verification (partial)；research_package.fda_documents (partial)
- **competitors**：research_package.competitor_comparison (partial)
- **unknowns**：research_package.unknowns (direct)；main_extra.open_items (partial)
- **conflicts**：research_package.conflicts (direct)
- 无语义候选：components_materials, workflow, commercial, china_implications, source_origin, coverage_matrix

### 04-EVOQUE（9 个语义候选区块）

- **specifications**：research_package.key_parameters (partial)；research_package.size_table (partial)
- **technology_principle**：research_package.technical_intro_zh (partial)
- **generation_evolution**：research_package.technology_timeline (partial)
- **patent_candidates**：research_package.patents (partial)
- **literature**：research_package.publications (partial)
- **premarket_verification**：research_package.engineering_verification (partial)；research_package.fda_documents (partial)
- **competitors**：research_package.competitor_comparison (partial)
- **unknowns**：research_package.unknowns (direct)；main_extra.open_items (partial)
- **conflicts**：research_package.conflicts (direct)
- 无语义候选：components_materials, workflow, commercial, china_implications, source_origin

### 05-VOLUSON-SIGNATURE-20（8 个语义候选区块）

- **system_components**：research_package.components (partial)
- **technology_principle**：research_package.technical_intro_zh (partial)
- **generation_evolution**：research_package.technology_timeline (partial)
- **patent_candidates**：research_package.patents (partial)
- **literature**：research_package.publications (partial)
- **clinical_trials**：research_package.clinical_evidence (partial)
- **premarket_verification**：research_package.engineering_verification (partial)；research_package.fda_documents (partial)
- **competitors**：research_package.competitor_comparison (partial)
- 无语义候选：indications, components_materials, workflow, commercial, china_implications, source_origin, coverage_matrix

### 06-INTELLIVUE-MX850（8 个语义候选区块）

- **system_components**：research_package.components (partial)
- **technology_principle**：research_package.technical_intro_zh (partial)
- **generation_evolution**：research_package.technology_timeline (partial)
- **patent_candidates**：research_package.patents (partial)
- **literature**：research_package.publications (partial)
- **clinical_trials**：research_package.clinical_evidence (partial)
- **premarket_verification**：research_package.engineering_verification (partial)；research_package.fda_and_safety_documents (partial)
- **competitors**：research_package.competitor_comparison (partial)
- 无语义候选：indications, components_materials, workflow, commercial, china_implications, source_origin, coverage_matrix

### 07-EVITA-V800（8 个语义候选区块）

- **system_components**：research_package.components (partial)
- **technology_principle**：research_package.technical_intro_zh (partial)
- **generation_evolution**：research_package.technology_timeline (partial)
- **patent_candidates**：research_package.patents (partial)
- **literature**：research_package.publications (partial)
- **clinical_trials**：research_package.clinical_evidence (partial)
- **premarket_verification**：research_package.engineering_verification (partial)；research_package.fda_documents (partial)
- **competitors**：research_package.competitor_comparison (partial)
- 无语义候选：indications, components_materials, workflow, commercial, china_implications, source_origin

### 08-HUGO-RAS（11 个语义候选区块）

- **indications**：research_package.indication (partial)；research_package.indication_k261444 (partial)
- **system_components**：research_package.components (partial)
- **specifications**：research_package.key_parameters (partial)
- **technology_principle**：research_package.technical_intro_zh (partial)
- **generation_evolution**：research_package.technology_timeline (partial)
- **patent_candidates**：research_package.patents (partial)
- **literature**：research_package.publications (partial)
- **regulatory**：research_package.fda_documents (partial)
- **premarket_verification**：research_package.engineering_verification (partial)；research_package.fda_documents (partial)
- **unknowns**：research_package.unknowns (direct)；main_extra.open_items (partial)
- **conflicts**：research_package.conflicts (direct)
- 无语义候选：components_materials, workflow, commercial, china_implications, source_origin, coverage_matrix

### 09-HARMONIC-1100（12 个语义候选区块）

- **indications**：main_extra.intended_use (partial)
- **system_components**：research_package.components (partial)
- **technology_principle**：research_package.technical_intro_zh (partial)
- **generation_evolution**：research_package.technology_timeline (partial)
- **patent_candidates**：research_package.patents (partial)
- **literature**：research_package.publications (partial)
- **clinical_trials**：research_package.clinical_evidence (partial)
- **regulatory**：research_package.fda_documents (partial)
- **premarket_verification**：research_package.engineering_verification (partial)；research_package.fda_documents (partial)
- **competitors**：research_package.competitor_comparison (partial)
- **unknowns**：research_package.unknowns (direct)；main_extra.open_items (partial)
- **conflicts**：research_package.conflicts (direct)
- 无语义候选：components_materials, workflow, commercial, china_implications, source_origin, coverage_matrix

### 10-MASIMO-ROOT（9 个语义候选区块）

- **system_components**：research_package.components (partial)
- **specifications**：research_package.key_parameters (partial)
- **technology_principle**：research_package.technical_intro_zh (partial)
- **generation_evolution**：research_package.technology_timeline (partial)
- **patent_candidates**：research_package.patents (partial)
- **literature**：research_package.publications (partial)
- **clinical_trials**：research_package.clinical_evidence (partial)
- **premarket_verification**：research_package.engineering_verification (partial)；research_package.fda_documents (partial)
- **competitors**：research_package.competitor_comparison (partial)
- 无语义候选：indications, components_materials, workflow, commercial, china_implications, source_origin, coverage_matrix

## 语义候选汇总
- 含语义候选的缺失区块总计：85（包括同名候选中已统计的区块）；详细每款见 `FLAGSHIP-002.schema-migration-map-v1.json` 的 `semantic_migration_candidates`。
- 无语义候选区块保持 missing；不得为消除 W002 而编造/填充内容。
