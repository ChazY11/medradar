# FLAGSHIP-001 · 50 轮迭代总结（2026-12-19）

## 1. 总体结果
- 自 FARAWAVE 1.0 31 mm v0.1 起，完成 **50 轮**连续迭代（每轮独立 PR、CI 15/15 后 squash merge；已记录 F-101 至 F-171，具体以 ROUNDS.md/LEDGER.md 为准）。
- 十款旗舰均已建立结构化 JSON 与中文档案：FARAWAVE、Micra AV2、TriClip G4、EVOQUE、Voluson Signature 20、IntelliVue MX850、Evita V800、Hugo RAS、HARMONIC 1100、Masimo Root。
- 所有产品均锁定主要监管身份（PMA/510(k)、型号、UDI、Product Code）并补充上市后 MAUDE/召回信息；FARAWAVE 达到深度证据层。
- 未部署公共前端、未修改生产数据库；生产发布冻结，ROLE 02 唯一负责。

## 2. FARAWAVE 1.0 31 mm（FLAGSHIP-001-01）
- 身份：REF M004PF41M401；UDI 00191506043148；PMA P230030（审批函 2024-01-30）；QZI。
- S007：审批函 2025-07-03（提交2024-11-25、修订2025-04-04）；新增持续 AF（episode duration <1年）PVI+后壁隔离；包含 FARAWAVE NAV；S007 IFU 与原版 PAF IFU 的适应证、人群、6类禁忌、WARNINGS/PRECAUTIONS 差异已建档。
- 标签注意：原版 IFU 有“>75岁数据有限”提示；S007 IFU 全文无该句；ADVANTAGE AF SSED 未报告>75岁亚组（入组年龄35–87，均值66.2）——不推断安全性。
- Bench/动物：SSED P230030B 提取导管8类测试、电缆、发生器 IEC60601-1/EMC、12项生物相容性、EO灭菌 SAL10^-6；12项猪研究/49头全部达标。
- PMA/鞘口径：P230030A审批函确认P230030；SSED页脚P240030为源文异常；IFU标明12F(4mm)，bench验收13.1Fr sheath并列保留。
- 专利：WO2018201037A1（PCT/US2018/029938；优先权2017-04-28；申请2018-04-27；公开2018-11-01；Farapulse Inc；Google状态Ceased）与US10172673B2（优先权2016-01-05；申请2017-09-21；授权2019-01-08；Active；29 claims）已取得公开页面全文并升级为B级；非FTO结论，官方状态待复核。
- 上市后：宽品牌MAUDE 5,665；精确31MM 862；精确UDI 21；召回Z-2278-2025（电极带潜在裂纹，Open, Classified）。
- 竞品：PulseSelect P230017 与 Abbott Volt P250022 已建立同领域档案；系统级ADVENT仅作参考，不能等同于31mm独立临床。

## 3. 其余九款旗舰
- **Micra AV2**：MC2AVR1、UDI 00763000078645、P150033/S161（2023-04-20）；无AV2专属已发表临床；MAUDE 3,438；召回Z-2127/2128为SmartSync软件提示；竞品AVEIR VR/AR/DR已建档。
- **TriClip G4**：P230007（2024-04-01）；G4 Delivery Systems TCDS0301-NT/NTW/XT/XTW（UDI 05415067047700/24/31/55）；TRILUMINATE Pivotal 350随机；MAUDE `TRICLIP G4 SYSTEM` 1,412；Z-0116/0117为CE/ROW/CLIN clip locking更正，不混同美国TCDS0301；G5系列独立区分；G4 implant REF/UDI仍未锁定。
- **EVOQUE**：P230013（2024-02-01）；4尺寸9850EV44/48/52/56US；TRISCEND II 400随机（259/133）；Breakthrough队列6月TR≤moderate 98.8% vs 21.6%、FS 5.299、30天MAE 27.4%、永久起搏14.7%；MAUDE 1,121；Z-2172-2026为输送系统标签更新；与TriClip的TTVR vs TEER对比已建档且禁止跨试验比较。
- **Voluson Signature 20**：K233692/K262393；Signature 20 UDI 00195278633804（MR Unsafe）与Signature 20 BT27 UDI 00198953121382（MR Safe）差异保留；MAUDE精确品牌无匹配；Voluson家族召回为旧型号/IC9-RS探头，不是Signature 20主机。
- **IntelliVue MX850**：型号866470、UDI 00884838070790；K210906/K231671/K221348/K251702；MAUDE 23；召回Z-0870-2026（未报警风险、Use error、全部序列号、1,913,441 units、Open Classified）。
- **Evita V800**：8422500、UDI 04048675542148、K222024（2023-05-16）；MAUDE 167；召回Z-1691-2021（Software design：重启/FiO2报警/SmartCare PS，18 units，Terminated）；IFU SW3.1n技术数据已提取（16.5kg/7kg/23.5kg/34kg、18.5in 1366×768、O2 2.7–6.0bar）。
- **Hugo RAS**：K250725（2025-12-03）/K261444（2026-11-13），SCV；Console/Arm Cart/Tower/多种器械共30条UDI；MAUDE 2,164；召回查询无匹配；Expand URO IDE 144例/6中心（成功率98.5%，grade≥3并发症3.7/1.9/17.9%）；da Vinci 5 (K232610, IS5000) 竞品文档。
- **HARMONIC 1100**：HAR1120/HAR1136、UDI 20705036026171/64等、K254196（2026-09-17）GEI；MAUDE 1,887；召回查询无匹配；已区分Ethicon原厂与Stryker再处理产品；完整IFU待取。
- **Masimo Root**：9515/9695/9904/9905、K151644/K142394、MWI；MAUDE 245；召回查询无匹配；多配置未定单一目标。

## 4. 横向产物
- 统一Schema与证据等级：[SCHEMA.md](SCHEMA.md)、[SCHEMA-AUDIT.md](SCHEMA-AUDIT.md)、[SCHEMA-NORMALIZATION.md](SCHEMA-NORMALIZATION.md)、[SCHEMA-COMPLETION-DEVICES.md](SCHEMA-COMPLETION-DEVICES.md)。
- 组合索引：[PORTFOLIO-STATUS.md](PORTFOLIO-STATUS.md)、`docs/data/flagship/PORTFOLIO.json`（十款身份、监管、MAUDE/召回、来源数、维度存在计数）。
- 同领域对比：[TRICUSPID-COMPARISON.md](TRICUSPID-COMPARISON.md)（EVOQUE vs TriClip）、Micra vs AVEIR、Hugo vs da Vinci 5。
- Schema归一化：10款JSON补齐 evidence_grade镜像、postmarket_maude/recalls顶层映射；4款设备补 regulatory/unknowns/conflicts。

## 5. 证据纪律与未决缺口
- MAUDE为品牌/制造者或查询层报告数，不能计算发生率/故障率；Death为报告分类，不等于裁定因果。
- 召回可能为软件/标签/组件范围更正，不能跨型号或跨地区外推；阴性查询不等于不存在。
- 临床结果不得跨试验、跨设计或跨终点比较。
- 仍缺：完整IFU/技术数据原文（多项）、bench/工程验证（多项）、TriClip G4 implant REF/UDI、Micra AV2专属临床、各产品专利族与竞品同口径、中国准入与商业化、完整BOM/算法/成本。
- 专利为公开页面B级文本，非法律FTO/侵权结论；S007 IFU与ADVANTAGE AF年龄亚组边界已记录。

## 6. 下一阶段建议优先级
1. 完成各产品完整IFU/技术数据与bench原文，升级C→A；
2. 补齐TriClip G4 implant、Micra AV2 AV2专属临床、EVOQUE长期证据；
3. 按同适应证/终点做竞品矩阵，避免跨试验比较；
4. 完成10款JSON剩余Schema维度；
5. 在发布窗口由ROLE 02执行生产发布；当前继续冻结。