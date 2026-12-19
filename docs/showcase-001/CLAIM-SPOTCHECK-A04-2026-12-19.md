# SHOWCASE-001 · A04 关键事实独立抽查（2026-12-19）

对象：A04《Masimo Root / rainbow / Radius：多参数平台、可穿戴与医院自动化生态》。
结论：7 个 FDA 510(k)、MDR、NCT、PubMed 记录均与报告/来源表一致；`claim_spotcheck_pending` 保留（厂商 IFU/宣传册、专利、正文逐句未核验）。

## 已核验
| 项目 | 报告/来源 | 实时核验 |
|---|---|---|
| K071047 | MASIMO PATIENT SAFETY NET；2007-06-08；MSX | openFDA 返回 Masimo Corporation / MASIMO PATIENT SAFETY NET / 2007-06-08 / MSX |
| K140188 | MASIMO ROOT MONITORING SYSTEM；2014-06-25；MWI | openFDA 返回一致 |
| K163334 | LiDCOunity v2 Hemodynamic Monitor；2017-06-05；DXG；Lidco | openFDA 返回 Lidco, Ltd. / LiDCOunity v2 Hemodynamic Monitor / 2017-06-05 / DXG |
| K191882 | Masimo Centroid System；2020-04-22；MWI | openFDA 返回一致 |
| K223498 | Radius VSM and Accessories；2023-06-01；MHX | openFDA 返回一致 |
| K250757 | Radius VSM and Accessories；2025-05-29；MHX | openFDA 返回一致 |
| K253417 | Masimo Root Monitoring System；2026-08-12；MWI | openFDA 返回一致 |
| MDR 8991876 | SAFETYNET 2018-10-24 malfunction | openFDA device/event 返回 mdr_report_key 8991876、Malfunction、brand SAFETYNET，一致 |
| NCT03043911 | Baylor Research Institute；COMPLETED；87 例；2017-09-19 至 2021-11-10 | CT.gov v2 返回 COMPLETED、enroll 87、start 2017-09-19、primary completion 2021-11-10、Baylor Research Institute，一致 |
| PubMed 41157526 | Wearable Devices in Healthcare Beyond the One-Size-Fits All Paradigm | NCBI esummary 返回同标题（Sensors, 2025-10-20），一致 |

## 核验方法
- openFDA 510(k)/device event、ClinicalTrials.gov v2、NCBI esummary。

## 未核验/保留
- Masimo Root/Radius 产品 PDF/IFU 全文、专利 US6770028 权利要求、厂商新闻稿内容、报告正文其余数字与结论；
- 标签保持 `partial_independent_verification`，`claim_spotcheck_pending` 未移除。