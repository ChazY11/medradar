# FLAGSHIP-001 · 十款旗舰产品组合证据索引（2026-12-19）

本表由各旗舰 JSON 自动汇总；详情见各产品目录。**未全部完成20维**；MAUDE 为品牌级报告数不是故障率；召回可能为组件/软件/标签更正；临床结果不得跨试验比较。

| ID | 产品 | 关键型号/UDI | 监管 | MAUDE | 召回/状态 | 当前状态 |
|---|---|---|---|---|---|---|
| FLAGSHIP-001-01 | Boston Scientific FARAWAVE 1.0 脉冲电场消融导管（31 mm） | 00191506043148 | P230030 | not extracted | Z-2278-2025 |  |
| FLAGSHIP-001-02 | Medtronic Micra AV2 无导线起搏器 | 00763000078645 | P150033 | total=3438; Death=200, Injury=1358, Malfunction=1880 | Z-2127-2025; Z-2128-2025 | initial_identity_and_regulatory_anchor; full 20-dim dossier pending |
| FLAGSHIP-001-03 | Abbott TriClip G4 经导管三尖瓣缘对缘修复系统 |  | P230007 | broad=2684; G4=1412; G4delivery=38 | Z-0116-2023; Z-0117-2023 | delivery models and UDI verified; TRILUMINATE SSED clinical results verified; clip implant REF/UDI pending |
| FLAGSHIP-001-04 | Edwards EVOQUE 经导管三尖瓣置换系统 |  | P230013 | total=1121; Death=91, Injury=998, Malfunction=32 | Z-2172-2026 | identity, four US sizes, UDI and eIFU verified; initial dossier; 20-dim clinical/postmarket pending |
| FLAGSHIP-001-05 | GE HealthCare Voluson Signature 20 妇产超声系统 | Signature 20/Signature 20 BT27 | K233692/K262393 | NOT_FOUND for Death/Injury/Malfunction; 0 matches | no matches | specific models/UDI and 510k locked; official IFU snippet and procurement snippets recorded; full IFU pending |
| FLAGSHIP-001-06 | Philips IntelliVue MX850 床旁患者监护仪 | 00884838070790 | K210906/K231671/K221348/K251702 | total=23; Injury=1, Malfunction=22, Death=0 | Z-0870-2026 | specific model/UDI/510k locked; official snippets recorded; full IFU pending |
| FLAGSHIP-001-07 | Dräger Evita V800 重症监护呼吸机 | 04048675542148 | K222024 | total=167; Injury=15, Malfunction=152, Death=0 | Z-1691-2021 | specific model/UDI/510k locked; official technical-data snippets recorded; full IFU PDF access blocked |
| FLAGSHIP-001-08 | Medtronic Hugo RAS 机器人辅助手术系统 |  | K250725/K261444 | total=2164; Injury=50, Malfunction=2114, Death=0 | no matches in executed queries; not proof of no recalls | system components and selected UDI locked; initial system-level dossier; clinical/bench/postmarket pending |
| FLAGSHIP-001-09 | Ethicon HARMONIC 1100 超声剪 | HAR1120/HAR1136 | K254196 | total=1887; Death=2, Injury=46, Malfunction=1839 | no matches in executed openFDA queries; not proof of absence | specific models/UDI and 510k locked; official-page snippets recorded; full IFU pending |
| FLAGSHIP-001-10 | Masimo Root 多参数患者监护平台 | 9515/9695/9904/9905 | K151644/K142394 | total=245; Death=2, Injury=2, Malfunction=241 | no matches in executed openFDA queries; not proof of absence | models/UDI and 510k locked; initial dossier; configuration-specific 20-dim evidence pending |

## 组合级缺口
- 专利全文/同族关系（FARAWAVE WO2018201037A1 等）仍待取得；
- 多数产品缺少完整 IFU/技术数据原文与 bench/工程验证；
- 临床证据覆盖不均：FARAWAVE/EVOQUE/TriClip/Hugo 有原始或摘要结果；Micra AV2 无 AV2 专属已发表临床；设备类（Voluson/IntelliVue/Evita/Root）尚缺临床/工程验证；
- 竞争者同口径矩阵仅对 FARAWAVE 做了 PulseSelect/Volt；其余待补。

产物：docs/data/flagship/PORTFOLIO.json