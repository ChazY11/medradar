# FLAGSHIP-002 证据等级分布总览（2026-12-20）

来源：最新 main 十款主档 `sources` 的 grade/evidence_grade 字段机械计数（FARAWAVE 使用 evidence_grade）。不是事实真伪/质量评分，也不替代逐条来源核验。

| 产品 | 来源数 | 等级分布（按原始 grade 值） |
|---|---:|---|
| FARAWAVE-01 | 29 | A: 17, B: 7, B/C: 1, C: 3, D: 1 |
| 02-MICRA-AV2 | 17 | A: 4, B: 3, C: 8, D: 1, E: 1 |
| 03-TRICLIP-G4 | 12 | A: 4, B: 6, C: 2 |
| 04-EVOQUE | 9 | A: 6, A/C: 1, B: 1, C: 1 |
| 05-VOLUSON-SIGNATURE-20 | 9 | A: 3, B: 2, C: 3, D: 1 |
| 06-INTELLIVUE-MX850 | 9 | A: 6, B: 1, C: 2 |
| 07-EVITA-V800 | 12 | A: 6, B: 2, C: 4 |
| 08-HUGO-RAS | 12 | A: 5, B: 4, C: 3 |
| 09-HARMONIC-1100 | 8 | A: 3, B: 2, C: 3 |
| 10-MASIMO-ROOT | 8 | A: 4, B: 2, C: 2 |
| **合计** | **125** | **A=58, A/C=1, B=30, B/C=1, C=31, D=3, E=1** |

## 说明

- 混合等级按原文保留：FARAWAVE 有 1 条 B/C、EVOQUE 有 1 条 A/C；未强行拆分。
- 等级占比只反映来源表结构，不代表产品临床优效、安全性或研究完整度；例如某些产品 A 级来源多但主要是 510(k)/UDI/召回记录，临床独立验证仍可能缺失。
- 各产品证据缺口与边界见 VALIDATION-BOUNDARIES-2026-12-20.md 与各 product research package。
- 本表与 SCHEMA-AUDIT.json 的 source_grades 机械计数同源；如两者不一致以主档 sources 计数为准。

