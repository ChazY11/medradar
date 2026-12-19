# SHOWCASE-001 · A01 关键事实独立抽查（2026-12-19）

对象：A01《GE HealthCare CARESCAPE：从模块化监护仪到可重组临床采集平台》。
结论：**关键监管/计数类事实抽查通过**；这不等于 A01 全量逐句核验，`qc.flags` 中的 `claim_spotcheck_pending` 仍保留，待 vendor 页面/手册/报告结论逐项核验。

## 已核验
| 项目 | 报告/来源声称 | 实时核验结果 |
|---|---|---|
| FDA 510(k) 编号 | K190008、K191106、K192972、K200494、K213234、K223531、K260343、K260656 | openFDA 510(k) **8/8** 返回；申请人/器械名与报告主线一致 |
| FDA 召回编号 | S10–S21 共 12 个：Z-0060-2015、Z-0202-2018、Z-0095-2019、Z-0096-2019、Z-0487-2018、Z-0213-2026、Z-0454-2026、Z-0754-2020、Z-0727-2020、Z-0747-2014、Z-0648-2014、Z-0363-2011 | openFDA recall `product_res_number` **12/12** 找到（2 个首次网络失败已重试成功）；产品描述与 GE CARESCAPE/PDM 主线一致 |
| MHX 分类 | 产品码 MHX，21 CFR 870.1025，Class II | openFDA classification 返回 Class **2**、regulation **870.1025** |
| MAUDE 计数 | S22：openFDA MAUDE `device.brand_name:CARESCAPE` 返回 10,729 条 | 实时查询 meta.results.total = **10,729**（与报告一致；仅表示报告数，不是患者数/故障数/发生率） |
| PubMed 检索计数 | S27：CARESCAPE[tiab] 返回 22 条 | NCBI esearch count = **22**（与报告一致；报告已注明混杂社会科学用法） |

## 核验方法
- 510(k): `https://api.fda.gov/device/510k.json?search=k_number:<K>&limit=1`
- 召回: `https://api.fda.gov/device/recall.json?search=product_res_number:%22<Z>%22&limit=1`
- 分类: `https://api.fda.gov/device/classification.json?search=product_code:MHX&limit=1`
- MAUDE: `https://api.fda.gov/device/event.json?search=device.brand_name:CARESCAPE&limit=1`
- PubMed: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=CARESCAPE%5Btiab%5D&retmode=json&retmax=0`

## 未核验（仍待）
- S23–S25 厂商产品页/宣传册、S26 用户手册的内容逐句核验（仅记录为厂商自述）；
- 报告正文除上述编号/计数外的所有细节、表格、比较结论；
- 因此 A01 的真实质量标签保持 `partial_independent_verification`，`claim_spotcheck_pending` 不升级为已消除。