# Medtronic Sonicision 7 无线弯钳超声分离系统

**英文正式名称**：Medtronic Sonicision 7 Curved Jaw Cordless Ultrasonic Dissection Device  
**产品 ID**：`SURG-SONICISION7-001`  
**研究状态**：首批研究完成；尚未接入生产网站、数据库或公共 PDF 流水线。

> 证据口径：A 为监管/注册一手资料，B 为论文或限定范围证据，C 为厂商页面/资料。厂商对比不等于独立临床优效；MAUDE 报告数不等于故障率。

## 30 秒结论

Sonicision 7 是无线超声分离系统，不是旧款 Sonicision 的简单改名。K212301 锁定四种一次性分离器、两种可复用发生器型号与共享电池：最小模式凝闭血管至 7 mm，最大模式至 5 mm。旧款资料常写统一 5 mm，直接搬过来会抹掉这一代最关键的模式差异。

## 1. 产品身份与监管锚点

- 制造商：Covidien, LLC / Covidien LP
- 集团：Medtronic
- 当前公开状态：Medtronic 加拿大官方页仍列示，含 Health Canada MDL 110532；其他地区状态不由此外推

| 监管记录 | 日期 | 范围 | 来源 |
|---|---|---|---|
| K212301 | 2021-11-15 | Sonicision 7 Curved Jaw Cordless Ultrasonic Dissection Device | [S01](#s01) |
| K180149 | 2018-03-26 | primary predicate；5 mm 旧款，不是本档案产品 | [S10](#s10) |

### 型号与 UDI 对照

| 型号 | Primary DI |
|---|---|
| SCD7A13 | 10884521794771 |
| SCD7A26 | 10884521794788 |
| SCD7A39 | 10884521794795 |
| SCD7A48 | 10884521794801 |
| SCG7AA | 10884521794818 |
| SCG7AB | 10884521794825 |
| SCBA | 10884521781627 / 10884521592889 |

## 2. 技术架构与主机—耗材关系

系统由一次性分离器、需清洁灭菌的发生器和只需清洁消毒的非无菌电池组成。无线不代表没有主机，而是把换能器、电池和控制软件集成到手持组件。四种长度是同一产品家族的规格，不应拆成四个旗舰。13 cm 型号的 ENT 适应证也不能外推到其他长度。

| 组件 | 公开角色 | 证据 |
|---|---|---|
| SCD7A13/26/39/48 | 无菌单患者使用弯钳超声分离器；四种长度 | [S01](#s01)、[S02](#s02) |
| SCG7AA / SCG7AB | 可复用超声发生器；用户清洁并灭菌；约 56.0 kHz | [S01](#s01)、[S02](#s02) |
| SCBA | 非无菌可复用 7.2 V 锂电池；用户清洁并消毒 | [S01](#s01)、[S02](#s02) |
| CBCA / SCBIGA / SCSTA | 电池充电器、插入导向器、灭菌托盘 | [S03](#s03) |

**未公开部分**：功率闭环、刀头振幅、频率跟踪算法、模式具体能量曲线和组织识别算法。

## 3. 核心参数与逐条证据

完整原文、文档版本、页码/表号和工程意义见对应 JSON。这里保留研发阅读所需的最小证据链。

| 参数 | 公开值 | 适用型号与条件 | 证据位置 |
|---|---|---|---|
| 系统组成 | 无菌一次性分离器 + 可复用发生器 + 非无菌可复用电池，三部分在手术室内组装 | Sonicision 7 系统；K212301 bundled 510(k) | [S01](#s01)，510(k) Summary p2 — Device Description，A 级，verified |
| 一次性器械型号与长度 | SCD7A13/26/39/48；13/26/39/48；器械直径 5 | 四种一次性弯钳分离器；K212301 表 1；每款为独立货号而非独立旗舰 | [S01](#s01)，510(k) Summary p1 — bundled component table，A 级，verified |
| 最小模式血管凝闭上径 | 最小模式可凝闭孤立血管至多且包括 7 | Sonicision 7 dissector + SCG7AA/SCG7AB；minimum mode；不是最大模式 | [S01](#s01)，Indications for Use / 510(k) Summary p2，A 级，verified |
| 最大模式血管凝闭上径 | 最大模式可凝闭孤立血管至多且包括 5 | Sonicision 7 dissector + SCG7AA/SCG7AB；maximum mode；用于更快解剖时 | [S01](#s01)，Indications for Use / 510(k) Summary p2，A 级，verified |
| 换能器谐振频率 | 约 56.0 | SCG7AA / SCG7AB；FDA 公开技术特征；约值 | [S01](#s01)，510(k) Summary p3 — Sonicision Reusable Generator，A 级，verified |
| 电池电气与处理 | 锂离子；7.2；非无菌、可充电、清洁消毒 | SCBA；不可把电池与需灭菌的 SCG7 发生器按同一流程处理 | [S01](#s01)，510(k) Summary p2–3 — Sonicision Reusable Battery Pack，A 级，verified |
| 患者接触材料 | 不锈钢、钛、PTFE、聚酰胺、聚碳酸酯、硅胶 | Sonicision 7 系统患者接触部分；K212301 公开材料清单；未公开各部件材料映射 | [S01](#s01)，510(k) Summary p3 — Patient Contacting Materials，A 级，verified |
| 一次性与复用边界 | 四种 SCD7A 单次使用；SCG7AA/AB 与 SCBA 非一次性 | SCD7A13/26/39/48；SCG7AA/AB；SCBA；openFDA UDI 与 FDA 组件描述一致 | [S02](#s02)，openFDA UDI results，A 级，verified |
| ENT 适用边界 | 仅 13 cm 型号另含耳鼻喉科适应证 | SCD7A13；不得外推至 26/39/48 cm | [S01](#s01)，Indications for Use，A 级，verified |
| 发生器标称使用次数 | 150 次手术后更换 | SCG7AB（官方订购信息）；SCG7AA 同族需 IFU 核对；厂商当前产品页与内部寿命测试报告 RE00108733 | [S03](#s03)，Features — A reusable generator enables / Ordering information，C 级，vendor_verified |
| 电池标称使用与容量变化 | 200 次手术；相对第一代容量增加 88% | SCBA；厂商当前产品页；88% 为代际相对值，非绝对容量 | [S03](#s03)，Features — reusable nonsterile battery pack / Ordering information，C 级，vendor_verified |
| 禁忌证 | 不用于切骨；不用于避孕性输卵管封闭 | Sonicision 7 dissector + generator；SCBA 项下另记 None known | [S01](#s01)，510(k) Summary p3 — Contraindications (SCD7AXX and SCG7AX)，A 级，verified |

## 4. 公开验证、论文与临床证据

FDA 公开了离体爆破、热学、急慢性动物、软件、电气、EMC 和人因验证。至多 7 mm 血管至少 21 天维持止血是慢性动物证据，不是人体随访。当前未找到产品级独立人体临床论文，厂商宣传册里的竞品对比只作为厂商内部测试线索。

- **离体爆破强度**：与 predicate 同类血管的凝闭后爆破强度相当。（[S01](#s01)）
- **离体热学**：多次肠系膜激活后，刀片与轴的最高温度和冷却时间与 predicate 相当。（[S01](#s01)）
- **急性动物**：与 predicate 的止血率和侧向热扩散相当。（[S01](#s01)）
- **慢性动物**：至多 7 mm 血管凝闭后至少 21 天维持止血；这是动物证据，不是人体 21 天结局。（[S01](#s01)）
- **软件/电气/EMC/人因**：IEC 62304 开发过程、IEC 60601-1-2 4th、IEC 60601-1:2005/A1:2012 与人因活动；K212301 未依赖人体临床试验。（[S01](#s01)）

## 5. 上市后安全信号

- MAUDE 精确品牌查询：19 条（[S07](#s07)）。品牌级报告计数，不是故障率或因果结论。
- **Z-2240-2021**：SCGAA 旧款发生器；不是 SCG7AA/SCG7AB。制造装配错误可能导致启动声音提示失效或器械不工作，并可能造成非预期热损伤、出血、组织损伤和治疗延迟。（[S05](#s05)）
- **Z-0332-2022**：CBCA 电池充电器，2 units OUS；与 Sonicision 7 附件生态相关，不是分离器召回。在机构保护接地故障或被旁路时，受影响充电器存在间歇性电击风险。（[S06](#s06)）
- 精确召回查询：HTTP 404 No matches found；精确查询阴性，不等于无召回。（[S09](#s09)）

**单例工程信号（MDR 22169547）**：钳口对位不良；制造商评估另发现钳口衬垫熔损。无患者并发症报告。对位异常与钳口受到过大外力一致；衬垫熔损与钳口内组织过少/无组织时反复闭合激活有关。单例不能推算总体风险。该记录只用于提出验证假设，不推算总体风险。

## 6. 耗材与商业模式

一次性分离器与复用发生器/电池构成清楚的耗材结构。官方页标称发生器 150 次、电池 200 次使用，为折旧模型提供了公开起点，但真实报废率、清洗成本与采购价仍未知。成本必须按 SCD7A、SCG7、SCBA、CBCA 分开算。

- 已核实：一次性分离器与复用发生器/电池分离；官方列示发生器 150 次、电池 200 次使用，支持按部件建立成本模型。
- 未核实：单把分离器采购价、复用件真实报废率、清洗灭菌成本、单次激活时长、利润率与渠道加价。
- 价格线索交接：产业深度 Agent：价格必须拆成 SCD7A、SCG7、SCBA、CBCA 四类，不能以整套报价反推一次性刀头毛利。

## 7. 研发人员下一步该查什么

### 最小与最大模式的输出曲线和真实激活时间如何标定？

当前证据：FDA 只公开模式对应血管直径与predicate对比结果，未公开能量曲线。

下一步：取得用户手册和台架原始数据，按组织类型/钳口压力/激活时间分层。

### 无线三部分系统的清洗灭菌如何成为设计约束？

当前证据：发生器需灭菌，电池仅消毒且非无菌；复用次数有厂商标称。

下一步：调查医院 CSSD 流程、复用件故障/报废与交叉污染控制。

### SCD7A39 对位和衬垫熔损对设计有何启示？

当前证据：仅有 MDR 单例，涉及外力与无组织激活。

下一步：做误用场景 FMEA、钳口对位公差、跌落与空载激活防护验证，不推断总体失效率。

## 8. 冲突与资料缺口

- **7 mm 与 5 mm**：不是相互冲突：最小模式 7 mm，最大模式 5 mm；旧款 K180149 的 5 mm 也不能覆盖 Sonicision 7。
- **SCGAA 召回**：Z-2240-2021 属于旧款 SCGAA，K212301 明确已纠正根因；不得写成 SCG7AA/AB 正在召回。
- **临床与厂商比较**：21 天止血为动物证据；宣传册中的竞品优劣为厂商内部测试，不是独立人体临床结论。

### 尚未公开或本轮未取得

- 完整 2021 用户手册与逐页技术规格
- SCG7AA 与 SCG7AB 公开差异
- 功率/振幅/频率跟踪与软件算法
- 独立人体临床与长期真实世界数据
- 专利—产品对应关系
- 各型号采购价、清洗与复用成本
- MAUDE 全量逐条型号/问题分层

## 9. 来源索引

<a id="s01"></a>**S01 · [FDA 510(k) K212301 — Sonicision 7 Curved Jaw Cordless Ultrasonic Dissection Device](https://www.accessdata.fda.gov/cdrh_docs/pdf21/K212301.pdf)**  
FDA；510k_summary；A 级；版本 K212301。System clearance 2021-11-15; models, 7/5 mm modes, components, materials, 56.0 kHz and preclinical evidence.

<a id="s02"></a>**S02 · [openFDA UDI — Sonicision 7 exact models and shared battery](https://api.fda.gov/device/udi.json?search=version_or_model_number:SCD7A13%20OR%20version_or_model_number:SCD7A26%20OR%20version_or_model_number:SCD7A39%20OR%20version_or_model_number:SCD7A48%20OR%20version_or_model_number:SCG7AA%20OR%20version_or_model_number:SCG7AB%20OR%20version_or_model_number:SCBA&limit=50)**  
FDA openFDA；udi；A 级；版本 openFDA last_updated 2026-12-01。Eight records: four single-use dissectors, two generator variants and two SCBA battery DIs; source last_updated 2026-12-01.

<a id="s03"></a>**S03 · [Medtronic Canada — Sonicision 7 official product page](https://www.medtronic.com/en-ca/healthcare-professionals/products/surgical-energy/ultrasonic-dissection/sonicision-7-curved-jaw-cordless-ultrasonic-dissection-device.html)**  
Medtronic；official_product_page；C 级。Ordering information and manufacturer use-life/capacity claims; Health Canada MDL 110532 noted on page; accessed 2026-12-23.

<a id="s04"></a>**S04 · [Medtronic — Sonicision 7 Curved Jaw Value Added Brochure](https://www.medtronic.com/content/dam/medtronic-wide/public/united-states/products/surgical-energy/sonicision-7-system-value-added-brochure.pdf)**  
Medtronic；official_brochure；C 级；版本 US-SE-2200091 / WF6351328。Manufacturer brochure US-SE-2200091, 08/2023; competitive claims remain vendor evidence, not independent clinical proof.

<a id="s05"></a>**S05 · [openFDA Recall Z-2240-2021 — Sonicision Reusable Generator SCGAA](https://api.fda.gov/device/recall.json?search=product_res_number:%22Z-2240-2021%22&limit=1)**  
FDA openFDA；recall；A 级；版本 Z-2240-2021 / res event 88271 / cfres 188264。Previous-generation SCGAA manufacturing assembly error; not SCG7AA/SCG7AB. K212301 states root cause corrected in subject device.

<a id="s06"></a>**S06 · [openFDA Recall Z-0332-2022 — Sonicision Battery Charger CBCA](https://api.fda.gov/device/recall.json?search=product_res_number:%22Z-0332-2022%22&limit=1)**  
FDA openFDA；recall；A 级；版本 Z-0332-2022 / res event 89024 / cfres 190299。CBCA charger, two units OUS; intermittent electric-shock risk under specified faulty/bypassed protective-earth condition.

<a id="s07"></a>**S07 · [openFDA MAUDE — SONICISION 7 exact brand query](https://api.fda.gov/device/event.json?search=device.brand_name:%22SONICISION%207%22&limit=1)**  
FDA openFDA；maude；B 级；版本 openFDA last_updated 2026-12-09。Nineteen brand-level reports at execution; not incidence or causality; source last_updated 2026-12-09.

<a id="s08"></a>**S08 · [FDA MAUDE MDR 22169547 — SCD7A39 jaw alignment and liner damage](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfmaude/detail.cfm?mdrfoi__id=22169547&pc=LFL)**  
FDA MAUDE；maude_case；B 级；版本 MDR 22169547 / report 1717344-2025-00767。Single SCD7A39 report; no patient complication; manufacturer found misalignment consistent with excess force and liner melting after repeated activation with too little/no tissue.

<a id="s09"></a>**S09 · [openFDA Recall — SONICISION 7 exact product-description query](https://api.fda.gov/device/recall.json?search=product_description:%22SONICISION%207%22&limit=10)**  
FDA openFDA；recall_query；B 级；版本 query executed 2026-12-23。HTTP 404 No matches found for this exact query; not proof of no recalls; broader Sonicision queries retrieved S05/S06.

<a id="s10"></a>**S10 · [FDA 510(k) K180149 — Sonicision Curved Jaw predicate system](https://www.accessdata.fda.gov/cdrh_docs/pdf18/K180149.pdf)**  
FDA；510k_summary；A 级；版本 K180149。Predicate system with SCDA13/26/39/48, SCGAA and SCBA; 5 mm indication, not to be substituted for Sonicision 7 parameters.

## 交付边界

Research-only additive files. No production database, public template, deployment or common PDF generator modified.

机器可读档案：`docs/data/surgical-flagships/sonicision-7.json`。验收：`python3 verifier/v18/verify.py`。
