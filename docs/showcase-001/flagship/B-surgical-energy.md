# 旗舰案例 B · 美敦力 vs 强生：外科能量、吻合器与微创外科的监管证据地图

状态：本轮新编旗舰简报；**只对下列 openFDA 510(k) 记录做过实时核验**。不把设备名称当成完整技术说明书，不把监管记录当成临床优效证据。

## 5 分钟结论
- Medtronic 相关申请人（Covidien / Valleylab / Covidien (Part of Medtronic)）在 openFDA 510(k) 记录中覆盖 LigaSure 血管闭合/切割、Signia 吻合器及 Tri-Staple / Endo GIA 装载单元；J&J 相关申请人（Ethicon Endo-Surgery）覆盖 Harmonic 超声剪、ENSEAL 组织闭合、Echelon 腔镜切割吻合器与 Proximate 线形吻合器。
- 产品码集中在 GEI（电外科器械）、GDW（外科吻合器）、GAG（吻合器附件/相关）等；同一产品码下不同代际和配置的差异必须逐条看 510(k) summary，而不能用产品码代替性能判断。
- 本轮验证了一条关键归属边界：搜索结果中的 Harmonic K112584 申请人是 Intuitive Surgical，不是 J&J/Ethicon；**未把它列入强生证据表**。

## 已核验记录（2026-12-19 实查 openFDA device/510k）
| 申请人（openFDA 原样） | 平台/产品线索 | K 号 | 决定日期 | 产品码 |
|---|---|---|---|---|
| Covidien | LigaSure Curved Jaw, Open Sealer/Divider Electrode 等 | K160331 | 2016-08-12 | GEI |
| Valleylab | LigaSure Vessel Sealing System / LigaSure Instruments | K043273 | 2005-01-05 | GEI |
| Covidien | Signia Stapler | K160176 | 2016-04-26 | GDW |
| Covidien, LLC | Signia Loading Unit, Tri-Staple 2.0 Cartridge | K151163 | 2015-05-29 | GDW |
| Covidien | Signia Small Diameter Reloads Including Regular (Round) Tip Version | K222641 | 2022-11-29 | GDW |
| Covidien (Part of Medtronic) | Signia Circular Adapter (Standard Length) / XL Length | K240881 | 2024-11-01 | GAG |
| Covidien (Part of Medtronic) | Tri-staple 2.0 Reloads; Endo GIA Reloads with Tri-Staple Technology 等 | K253657 | 2026-04-10 | GDW |
| Ethicon Endo-Surgery, LLC | HARMONIC 1100 Shears (HAR1120; HAR1136) | K254196 | 2026-09-17 | GEI |
| Ethicon Endo-Surgery, Inc. | ECHELON FLEX Powered Vascular Stapler with Advanced Placement Tip 等 | K141952 | 2014-11-24 | GDW |
| Ethicon Endo-Surgery, LLC | Echelon Contour Curved Cutter 等 | K200420 | 2020-06-29 | GDW |
| Ethicon Endo-Surgery, LLC | Echelon Gray Cartridge, Model ERC45M | K080839 | 2008-05-21 | GDW |
| Ethicon Endo-Surgery, LLC | ENSEAL G2 Articulating Tissue Sealers（Straight/Curved Jaw） | K122797 | 2013-01-25 | GEI |
| Surgrx, Inc. | ENSEAL PTC Tissue Sealing Device / ENSEAL PTC Trio / ENSEAL Vessel Sealing and Hemostasis System | K061526 / K070165 / K072177 | 2006-06-15 / 2007-01-29 / 2007-09-05 | GEI |
| Ethicon Endo-Surgery, Inc. | ENDOPATH AND PROXIMATE Linear Cutters and Staplers / PROXIMATE Reloadable Articulating Linear Stapler | K951546 / K932476 | 1995-06-21 / 1993-12-01 | GCJ / GAG |

核验方法：逐条查询 `https://api.fda.gov/device/510k.json?search=k_number:<K>&limit=1`，上表只收录返回的 k_number、device_name、applicant、decision_date、product_code 均存在的记录。

## 初步竞争判断（明确区分事实与推断）
- 事实：Medtronic 侧公开记录同时出现 LigaSure（血管闭合/切割）、Signia（吻合器）与 Tri-Staple/Endo GIA 装载单元；J&J 侧同时出现 Harmonic（超声剪）、ENSEAL（组织闭合）、Echelon（腔镜吻合器）与 Proximate（线形吻合器）。
- 推断（待全文验证）：两条路线不是单一产品对单一产品，而是「能量平台 + 器械/耗材 + 吻合器生态」的系统竞争；评估时需按适应证、闭合口径、吻合钉高度/组织厚度、器械通道和耗材经济性分层，不能只比较能量类别。
- 未知：本轮未核验各产品 510(k) summary 全文，未确认具体型号的血管闭合时间、密封强度、热扩散范围、钉高/钉数、兼容主机、再处理限制、不良事件率或临床优效性；这些字段不得在宣传中给出数字。
- 专利/论文：本简报未对专利与产品做应用关系归因；任何专利—产品关联需单独核验权利要求、受让人和产品型号，当前标为未知。

## 原始来源与下钻入口
- 查询接口示例：`https://api.fda.gov/device/510k.json?search=k_number:K254196&limit=1`（替换 K 号可复核上表每一条）。
- 生产站内既有相关报告：[B04 Medtronic PulseSelect 与 Affera](https://medradar.icu/library/B04)（电生理消融，不是外科能量）；[E04 J&J MedTech OTTAVA](https://medradar.icu/library/E04)（机器人与数字外科战略）；本案例的外科能量/吻合器专报尚未进入 36 份 library manifest，属于下一轮补齐项。
- 质量标签：本简报为「Verified_Regulatory_List（仅监管记录实时核验）」，技术参数/临床性能标签为「Unknown」。