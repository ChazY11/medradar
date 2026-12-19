# FLAGSHIP-001 · Schema 与证据等级审计（2026-12-19）

对十款旗舰 JSON 的顶层维度存在性与来源等级做机械审计；仅表示字段存在，不代表内容完整或质量相同。

| 产品 | 来源数 | 来源等级计数 | 缺失顶层维度 |
|---|---:|---|---|
| Boston Scientific FARAWAVE 1.0 脉冲电场消融导管（31 mm） | 28 | {"C":3,"A":17,"B":6,"E":1,"D":1} | none |
| Medtronic Micra AV2 无导线起搏器 | 13 | {"A":3,"B":3,"D":1,"C":5,"E":1} | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, recalls, commercial, competitors, china_implications, unknowns, conflicts, source_origin |
| Abbott TriClip G4 经导管三尖瓣缘对缘修复系统 | 5 | {"A":3,"B":2} | system_components, specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, premarket_verification, recalls, commercial, competitors, china_implications, unknowns, conflicts, source_origin, coverage_matrix |
| Edwards EVOQUE 经导管三尖瓣置换系统 | 7 | {"A":6,"B":1} | specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, premarket_verification, recalls, commercial, competitors, china_implications, unknowns, conflicts, source_origin |
| GE HealthCare Voluson Signature 20 妇产超声系统 | 6 | {"A":2,"C":1,"D":1,"B":2} | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, regulatory, premarket_verification, recalls, commercial, competitors, china_implications, unknowns, conflicts, source_origin, coverage_matrix |
| Philips IntelliVue MX850 床旁患者监护仪 | 5 | {"A":3,"C":1,"B":1} | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, recalls, commercial, competitors, china_implications, unknowns, conflicts, source_origin, coverage_matrix |
| Dräger Evita V800 重症监护呼吸机 | 8 | {"A":4,"C":3,"B":1} | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, premarket_verification, recalls, commercial, competitors, china_implications, unknowns, conflicts, source_origin |
| Medtronic Hugo RAS 机器人辅助手术系统 | 9 | {"A":4,"B":3,"C":2} | indications, system_components, specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, regulatory, premarket_verification, recalls, commercial, china_implications, unknowns, conflicts, source_origin, coverage_matrix |
| Ethicon HARMONIC 1100 超声剪 | 7 | {"A":2,"C":3,"B":2} | indications, system_components, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, regulatory, premarket_verification, recalls, commercial, competitors, china_implications, unknowns, conflicts, source_origin, coverage_matrix |
| Masimo Root 多参数患者监护平台 | 4 | {"A":2,"B":2} | indications, system_components, specifications, components_materials, technology_principle, workflow, generation_evolution, patent_candidates, literature, clinical_trials, regulatory, premarket_verification, recalls, commercial, competitors, china_implications, unknowns, conflicts, source_origin, coverage_matrix |

## 审计结论
- 各产品 JSON 由不同轮次形成，顶层结构并非完全一致；FARAWAVE 有完整 Schema 字段，较新档案采用简化结构（identity/sources/postmarket/coverage_matrix 等）。
- 后续统一路径：把 `postmarket` 嵌套的 MAUDE/recall 映射到标准 `postmarket_maude`/`recalls`，并在不失真前提下补齐 `indications/system_components/components_materials/technology_principle/workflow/generation_evolution/patent_candidates/literature/clinical_trials/regulatory/commercial/china_implications/unknowns/conflicts/source_origin`。
- 当前所有产品均有 identity 与 sources；较新产品多数有 postmarket 记录；专利全文、完整临床/竞品与工程验证仍是主要缺口。

产物：docs/data/flagship/SCHEMA-AUDIT.json