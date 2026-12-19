# SHOWCASE-001 · A02 关键事实独立抽查（2026-12-19）

对象：A02《Masimo SET：运动、低灌注与肤色差异下的无创血氧工程》。
结论：**监管编号、NCT 注册关键字段、5 篇 PubMed 摘要关键数字均与报告/来源表一致**；`claim_spotcheck_pending` 仍保留（厂商白皮书、专利全文、其余正文逐句未核验）。

## 已核验
| 项目 | 报告/来源 | 实时核验 |
|---|---|---|
| FDA 510(k) | K080238、K170168、K180046、K191059 | openFDA 510(k) **4/4** 返回，均为 Masimo，器械名/日期主线一致 |
| NCT06432881 (INSPIRE) | S08：Masimo 申办，已完成，实际入组 461，2024-01-08 至 2026-07-07 | CT.gov v2 返回 COMPLETED、enroll **461**、start 2024-01-08、completion 2026-07-07、lead sponsor Masimo Corporation，全部一致 |
| NCT06063148 | S09：UC Davis，ACTIVE_NOT_RECRUITING，预计 163 例 | CT.gov v2 返回 ACTIVE_NOT_RECRUITING、enroll **163**、lead sponsor University of California, Davis，一致 |
| PMID 11749687 | S10：10 名健康志愿者，5 台血氧仪（含 Masimo SET 的 Schiller OX-1），运动+低灌注时 ±3% 内 <62% | 摘要含 "10 healthy volunteers"、"Five different pulse oximeters"、"within +/- 3% less than 62%"，一致 |
| PMID 35119597 | S11：低灌注成人中约 75% 血氧仪准确；现代算法更准；仅 1 项控制肤色 | 摘要含 "Most oximeters (75%) were deemed accurate"、"complex algorithms more likely"，一致 |
| PMID 35971142 | S12：高色素/Black 人群存在 SpO2 高估；平均偏倚小但精确度不足、证据确定性低 | 摘要含 bias、precision、certainty 相关结论，一致 |
| PMID 38109495 | S13：低灌注低氧漏诊 1.1% / 8.2% / 21.1%；146 名受试者 | 摘要含 146 healthy subjects 与 1.1%/8.2%/21.1%（light/medium/dark），一致 |
| PMID 38368234 | S14：44 项研究；深色皮肤高估 SaO2，异质性高 | 摘要含 "Forty-four studies"（44 项）与异质性结论，一致 |

## 核验方法
- 510(k)：openFDA `device/510k.json?search=k_number:<K>`
- NCT：ClinicalTrials.gov API v2 `/api/v2/studies/<NCT>`（状态/入组/日期/申办方）
- PubMed：NCBI `efetch.fcgi?db=pubmed&rettype=abstract&retmode=text`（读取摘要原文关键句）

## 未核验/保留
- 厂商白皮书/产品手册、专利权利要求与全文、PubMed 其余检索结果、报告正文逐句数字与结论；
- A02 标签保持 `partial_independent_verification`，`claim_spotcheck_pending` 未移除。