# Medtronic Micra AV2 · 20 分钟深读稿

> 版本：2026-12-20；证据口径：`02-MICRA-AV2.research-package-v1.json` + `02-MICRA-AV2.json`。旧 Micra TPS 数据不归到 AV2；MAUDE 报告数不是发生率；厂商寿命为建模声明。

## 0. 三层阅读路径

- **30 秒**：Micra AV2（MC2AVR1）是 Medtronic 无导线起搏器，PMA P150033 / S161（2023-04-20）；VDD 心房机械感知；约 0.8 mL、1.75 g；MR Conditional（SureScan ≤3T 厂商片段）；AV2 专属已发表证据以综述/建模/病例报告为主，仍缺已完成的大规模随机/长期对照结果。
- **5 分钟**：区分 P150033B（2016 旧 Micra TPS）与 S161（AV2 新模型）；理解物理规格、寿命声明、AV2 文献与在研试验；区分品牌 MAUDE 与植入物本体/软件召回。
- **20 分钟**：继续读尺寸/材料线索、临床证据等级、MAUDE/召回边界、三问研发与未知项。

## 1. 身份与监管

- 制造商：Medtronic, Inc.；品牌/型号：Micra AV2 / **MC2AVR1**；UDI-DI **00763000078645**（GS1 Primary）；描述：TPS MC2AVR1 MICRA AV2 US。
- PMA：P150033；**S161 于 2023-04-20 批准** Micra VR2/AV2 新型号（openFDA PMA，M02，A 级）；Product Code **PNJ**；Leadless pacemaker；21 CFR 870.3610；Class 3。
- UDI 属性：Sterile、single use、Rx、MR Conditional；public version 2026-05-06（M01，A 级）。
- 注意：openFDA UDI is_combination_product=true 为原始字段值，需结合实际 IFU/法规解释，目前不据此下结论。

## 2. 物理规格与寿命声明（C 级厂商来源）

- 体积 **0.8 mL**；质量 **1.75 g**；长度 **25.9 mm**；外径 **6.7 mm / 20.1 Fr**（Medtronic 官方产品页片段，M16）。
- 电池：Lithium-hybrid CFx silver vanadium oxide（官方规格片段，C 级）。
- MRI：MR Conditional；SureScan 官方片段称 **≤3T，包括 low-field MRI**（M12/M16，C 级）；完整 MRI 条件/扫描时长/部位仍待 IFU 原文。
- 寿命（厂商声明）：projected median longevity nearly **16–17 years**；>80% projected to need one device for life（brochure 片段，M17，C 级）。这是模型声明，不是临床随访结果；依赖起搏比例、振幅、阻抗等条件；不得写成实测寿命。

## 3. 临床证据：legacy 与 AV2 专属必须分开

- **legacy P150033B（2016 旧 Micra TPS，非 AV2）**：744 例入组/725 例尝试/719 例植入；6 个月 adequate PCT 292/297 = **98.3%**（M04，A 级）。这是前代平台数据，不能归到 AV2。
- AV2 专属已发表文献（2026-12-20 PubMed 核实，详见 publications）：
  1. 2024 Heart International 叙述性综述（PMID 39885931；DOI 10.17925/HI.2024.18.2.3）；
  2. 2025 Cardiovascular Engineering and Technology 虚拟患者 AVS 算法建模（PMID 40425938；DOI 10.1007/s13239-025-00783-0）；
  3. 2025 Future Cardiology 装置寿命建模（PMID 40671373；DOI 10.1080/14796678.2025.2527466）；
  4. 2025 HeartRhythm Case Reports 单例病例（PMID 40951655；PMC12432903；2025;11(7):621–625；DOI 10.1016/j.hrcr.2025.04.003）；
  5. 2026 Journal of Cardiology Cases 固定爪（tine）断裂迁移病例（PMID 42395938）；
  6. 2026 EHJ Case Reports 取出界面内镜病例（PMID 42281567）。
- 结论边界：以上为综述、建模或单例病例报告；无已完成的大规模 AV2 专属随机对照或长期前瞻性对照结果；病例报告不能用于计算发生率或疗效比较。
- 在研试验（注册信息，不是结果）：
  - NCT07356505（EMAV2，RECRUITING，150 例，UZ KU Leuven）；
  - NCT07344961（DANCE AFIB，RECRUITING，50 例，Northwell Health）。
- 研发启示：对外宣称应把 AV2 表述为工程迭代 + VDD 算法，而不是引用旧平台 98.3% 当作 AV2 疗效。

## 4. 上市后：MAUDE 与召回要分层归因

- 品牌 MAUDE（Micra AV2）共 **3,438 条**：Death 200、Injury 1,358、Malfunction 1,880（M08，B 级）；这是品牌层报告，不全是 MC2AVR1，不能当作 AV2 专属发生率；Death 为报告类型而非因果裁定。
- 抽样前 100 条型号：MC2AVR1 89 / MC2AVR1-DELSYS 11（研究包记录）。
- 召回 **Z-2127-2025 / Z-2128-2025**（M09）：主题为 SmartSync 软件电重置提示显示错误；组件含 **Micra VR2 AV2 application D00U022**；这是软件应用召回，不是 AV2 植入本体失效召回。
- 单例 MDR 18669092：MC2AVR1，事件日期 2024-01-29；为单例报告，无裁定因果。
- 边界：不能把品牌层 MAUDE 全部归因 AV2；不能把 SmartSync 软件召回当作植入物本体失效；MAUDE 是报告数据库。

## 5. 竞品边界

- Abbott AVEIR VR/AR/DR 为同领域无导线起搏器竞品（M14/M15）。
- 不做跨试验疗效比较；不把 AVEIR 或旧 Micra TPS 研究外推到 AV2。

## 6. 研发问题（研究包 rd_questions）

1. **Micra AV2 是否有 AV2 专属临床证据？** 有 AV2 专属综述/建模/病例报告（2024–2026），但无已完成的大规模随机/长期对照结果；legacy P150033B 98.3% 不能归 AV2；EMAV2/DANCE AFIB 仍招募中。
2. **品牌 3,438 条 MAUDE 和 SmartSync 召回怎么归因？** 品牌层 MAUDE 混合型号，不能全归 MC2AVR1；Z-2127/Z-2128 是 SmartSync 软件电重置提示显示错误（组件 Micra VR2 AV2 application D00U022），不是植入物本体召回。
3. **0.8 mL/1.75 g 和 16–17 年寿命能直接支撑优势宣称吗？** 物理尺寸为官方产品片段（C 级）；16–17 年/80% 一生一枚为厂商模型声明，依赖起搏条件，无独立 AV2 长期随访；竞品对比需标注来源与假设。

## 7. 证据等级与未知项

- A 级：openFDA UDI、PMA P150033/S161、P150033B SSED（legacy TPS）、召回记录；
- B 级：MAUDE 品牌汇总；PubMed 文献为同行评议证据，但类型为综述/建模/病例报告；
- C 级：Medtronic 官方产品页/规格页/宣传册片段（物理规格、SureScan ≤3T、寿命声明）；
- 未知项：完整 S161 SSED/批准信原文；AV2 专属长期真实世界/随机对照结果；完整 IFU/Reference Manual、MRI 条件完整句、适应证/禁忌证；MC2AVR1 UDI 级 MAUDE 逐条审计；SmartSync 修复版本/验证；专利与竞品同口径矩阵。

## 8. 一页结论

Micra AV2 的监管与物理规格线索清晰，但临床证据层级必须分清：legacy TPS 数据不能归 AV2；AV2 专属文献目前主要是综述、建模与单例病例；厂商寿命为模型声明；MAUDE/召回需区分品牌层、软件应用与植入物本体。完整 S161/IFU/长期对照结果是下一步关键缺口。
