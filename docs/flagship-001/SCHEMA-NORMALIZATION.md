# FLAGSHIP-001 · Schema 归一化记录（2026-12-19）

按迭代40的审计结果，对全部10个产品JSON做无损字段映射：

- `sources[].evidence_grade`：凡只有 `grade` 的来源，镜像生成 `evidence_grade`（原 `grade` 保留）；
- `postmarket_maude`：从 `postmarket.maude` 复制到顶层标准字段；
- `recalls`：从 `postmarket.recalls` 复制到顶层标准字段；
- `schema_normalization`：每个产品JSON记录本次归一化。

说明：这是命名映射，不新增或推断任何事实；`indications/system_components/...` 等尚未提取的维度仍按缺口保留，未填充占位内容。

## 映射统计
| 文件 | 来源evidence_grade新增 | 顶层映射 |
|---|---:|---|
| FARAWAVE-01 | 3 | - |
| 02-MICRA-AV2 | 13 | postmarket_maude, recalls |
| 03-TRICLIP-G4 | 5 | postmarket_maude, recalls |
| 04-EVOQUE | 7 | postmarket_maude, recalls |
| 05-VOLUSON-SIGNATURE-20 | 6 | postmarket_maude, recalls |
| 06-INTELLIVUE-MX850 | 5 | postmarket_maude, recalls |
| 07-EVITA-V800 | 8 | postmarket_maude, recalls |
| 08-HUGO-RAS | 9 | postmarket_maude, recalls |
| 09-HARMONIC-1100 | 7 | postmarket_maude, recalls |
| 10-MASIMO-ROOT | 4 | postmarket_maude, recalls |

## 下一步
- 为各产品补齐 `indications/system_components/components_materials/technology_principle/workflow/generation_evolution/patent_candidates/literature/clinical_trials/regulatory/commercial/china_implications/unknowns/conflicts/source_origin`，仅在取得可核实原始资料时写入。