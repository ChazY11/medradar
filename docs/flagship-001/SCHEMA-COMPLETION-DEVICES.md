# FLAGSHIP-001 · 设备类 Schema 补全（Voluson/IntelliVue/Evita/Root）

本次仅在已有可核实资料基础上补 standard 字段，不新增未核实声明：

- `regulatory`：从 openFDA 510(k)/UDI 已验证信息复制 K 编号、日期、产品码、型号/UDI；
- `unknowns`：列出仍缺的 IFU/临床/工程/专利/竞品等；
- `conflicts`：保留已知冲突（Voluson MRI版本/屏幕深度来源；IntelliVue召回根因边界；Evita重量口径已按IFU 3.1n解决；Root品牌MAUDE混合配置）。

## 变更产品
- 05-VOLUSON-SIGNATURE-20
- 06-INTELLIVUE-MX850
- 07-EVITA-V800
- 10-MASIMO-ROOT

其余产品仍按其既有字段结构；后续继续补齐 indications/system_components/components_materials/technology_principle/workflow/generation_evolution/patent_candidates/literature/clinical_trials/premarket_verification/commercial/china_implications/source_origin。

产物：对应4个 docs/data/flagship/*.json