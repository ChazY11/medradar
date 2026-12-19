# SHOWCASE-001 · A03 关键事实独立抽查（2026-12-19）

对象：A03《GE Aisys CS² / Avance CS²：从数字气体输送到受限闭环麻醉》。
结论：监管编号、NCT、PubMed 摘要数字均与报告/来源表一致；`claim_spotcheck_pending` 保留（厂商页/手册/专利全文/正文逐句未核验）。

## 已核验
| 项目 | 报告/来源 | 实时核验 |
|---|---|---|
| K170872 | Aisys CS2，2017-08-15，Datex-Ohmeda，BSZ | openFDA 510(k) 返回一致：Datex-Ohmeda, Inc. / Aisys CS2 / 2017-08-15 / BSZ |
| K172045 | Avance CS2 / Aisys CS2 等多型号；2017-11-03；BSZ | openFDA 返回 Datex-Ohmeda, Inc. / 2017-11-03 / BSZ；device_name 含 Aestiva/Avance/Aisys 系列 |
| K211171 | CARESCAPE Respiratory Modules E-sCO/E-sCOV/E-sCOVX/E-sCAiO；2021-10-21；CCK | openFDA 返回 GE Healthcare Finland Oy / E-sCO, E-sCOV, E-sCOVX, E-sCAiO / 2021-10-21 / CCK，一致 |
| P210018 | Et Control，2022-03-17，Datex-Ohmeda/GE | openFDA PMA 返回 Datex-Ohmeda, Inc., A General Electric Company / Et Control / 2022-03-17 |
| 召回 Z-0009-2014 | PCV-VG 过度输送潮气量；2013-09-16 | openFDA recall 返回，描述含 GE Healthcare Aisys/Amingo/Avance/Avance CS2 |
| 召回 Z-0083-2025 | 呼吸回路误接 ACGO；2024-07-12 | openFDA recall 返回，描述含 Aisys CS2 with Et Control |
| 召回 Z-3191-2026 | 自动切换 Alternate O2 control；2026-07-30 | openFDA recall 返回，描述含 Aisys CS2 with Et Control |
| NCT02972892 (MASTER) | COMPLETED；2017-06-09 至 2018-09-05；实际入组 248；GE Healthcare | CT.gov v2 返回一致 |
| PubMed 39028663 | MASTER：EtAA 98% vs 45.7%；EtO2 86.3% vs 41%；响应 75s vs 158s；210 成人 | 摘要原文含 210 adult patients、98% vs 45.7%、86.3% vs 41%、75 vs 158 seconds，一致 |

## 核验方法
- openFDA 510(k)/PMA/recall 按 K/P/Z 编号查询；
- ClinicalTrials.gov API v2 `studies/NCT02972892`；
- NCBI `efetch` PubMed 39028663 摘要全文。

## 未核验/保留
- Aisys CS² 官方产品页、专利 US8752544B2 全文/权利要求、PubMed 检索计数、报告正文其余数字与结论；
- 标签保持 `partial_independent_verification`，`claim_spotcheck_pending` 未移除。