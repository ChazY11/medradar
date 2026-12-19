# FLAGSHIP-001 · 组合证据索引（迭代48刷新，2026-12-19）

数据来源：十款旗舰最新 JSON（main）。`维度`为18项可选字段机械存在计数，**不是完整度评分**；MAUDE/召回为品牌/查询层，不能计算发生率；临床结果不得跨试验比较。

| 产品 | 关键型号/UDI | 监管锚点 | 来源数 | 维度存在 | MAUDE | 召回/查询 |
|---|---|---|---:|---:|---|---|
| Boston Scientific FARAWAVE 1.0 脉冲电场消融导管（31 mm） | 00191506043148 | P230030 | 29 | 18/18 | not extracted | Z-2278-2025 |
| Medtronic Micra AV2 无导线起搏器 | 00763000078645 | P150033 | 15 | 3/18 | total=3438; Death=200, Injury=1358, Malfunction=1880 | Z-2127-2025; Z-2128-2025 |
| Abbott TriClip G4 经导管三尖瓣缘对缘修复系统 |  | P230007 | 6 | 4/18 | broad=2684; G4=1412; G4delivery=38 | Z-0116-2023; Z-0117-2023 |
| Edwards EVOQUE 经导管三尖瓣置换系统 |  | P230013 | 7 | 5/18 | total=1121; Death=91, Injury=998, Malfunction=32 | Z-2172-2026 |
| GE HealthCare Voluson Signature 20 妇产超声系统 | Signature 20/Signature 20 BT27 | K233692/K262393 | 6 | 4/18 | NOT_FOUND for Death/Injury/Malfunction; 0 matches | no matches |
| Philips IntelliVue MX850 床旁患者监护仪 | 00884838070790 | K210906/K231671/K221348/K251702 | 5 | 4/18 | total=23; Injury=1, Malfunction=22, Death=0 | Z-0870-2026 |
| Dräger Evita V800 重症监护呼吸机 | 04048675542148 | K222024 | 8 | 4/18 | total=167; Injury=15, Malfunction=152, Death=0 | Z-1691-2021 |
| Medtronic Hugo RAS 机器人辅助手术系统 |  | K250725/K261444 | 9 | 2/18 | total=2164; Injury=50, Malfunction=2114, Death=0 | no matches in executed queries; not proof of no recalls |
| Ethicon HARMONIC 1100 超声剪 | HAR1120/HAR1136 | K254196 | 7 | 1/18 | total=1887; Death=2, Injury=46, Malfunction=1839 | no matches in executed openFDA queries; not proof of absence |
| Masimo Root 多参数患者监护平台 | 9515/9695/9904/9905 | K151644/K142394 | 4 | 3/18 | total=245; Death=2, Injury=2, Malfunction=241 | no matches in executed openFDA queries; not proof of absence |

## 组合缺口（不变）
- 多个产品仍缺完整 IFU/bench/临床/竞品/商业化/中国影响等维度；机械存在字段不等于内容完整。
- FARAWAVE专利仅B级公开页面文本；FARAWAVE WO2018201037A1 Google状态Ceased，US10172673B2 Google状态Active，需官方复核。
- MAUDE/召回和临床比较边界沿用各产品报告及证据纪律。

产物：docs/data/flagship/PORTFOLIO.json