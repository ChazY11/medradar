# FLAGSHIP-001-02 · Medtronic Micra AV2 无导线起搏器

> 证据升级：2026-12-23。目标为 MC2AVR1／UDI-DI 00763000078645。研究分支现有 21 条来源、18 项关键参数、6 篇精确型号出版物。线上页面与 PDF 尚未按本轮证据重生成。

## 精确身份与监管

- 制造商：Medtronic, Inc.；型号：MC2AVR1；Product Code PNJ；Class 3；21 CFR 870.3610。
- UDI 描述为 TPS MC2AVR1 MICRA AV2 US；无菌、一次性、Rx、MR Conditional。
- P150033/S161 于 2023-04-20 批准 Micra VR2 与 AV2 两个新型号。
- M18 是 FDA 原始 PMA 网页记录：2022-11-04 收到，Normal 180 Day Track，变更理由为 Labeling Change - Indications/instructions/shelf life/tradename。
- S161 批准信和 SSED 仍未取得。常规 A/B PDF 路径没有返回有效文件，不能用原始 P150033B 代替 S161 临床证据。

## 官方适应证和禁忌证已补全到网页级

M19 是 Medtronic 官方完整标签网页，不再只是搜索片段：

- MC2AVR1 用于 VDD 起搏；静息时提供 AV 同步，高活动时提供 VVIR 频率应答。
- 适用于无 AF、伴阵发性 AF，或伴持续性 AF 但仍计划恢复窦律的阵发性/永久性高度 AV block 患者。
- 仅设计用于右心室。AV 同步随患者状况和活动变化，高窦率时可能受限，不能写成持续双腔起搏。
- 禁忌证涉及 7.8 mm／23 Fr 导入鞘或右侧植入条件、机械三尖瓣、其他植入器械干扰、12.5 cm 内遥测不足，以及肝素、接触材料、造影剂和激素相关风险。
- 23 Fr 是导入鞘条件，不是 AV2 本体外径；本体外径另为 6.7 mm／20.1 Fr。
- 网页标签不替代完整 IFU 或 MRI technical manual。

## AV2 相比旧 Micra AV 的四项算法变化

M20（PMC11781367）为 AV2 精确型号综述：

1. **Auto+ A3 Threshold**：用滤波后的真实 A3 振幅自动设置阈值，目标是高于 A3、低于 A7。
2. **AV conduction mode switch**：低限频率由旧 AV 固定 40 bpm 改为 AV2 可编程 40–70 bpm，标称 50 bpm。
3. **Auto PVAB**：上限跟踪由 115 提至 135 bpm；Min PVAB 可至 425 ms，PVAB switch rate 标称 90 bpm。425 ms 并非适合所有患者，需按 A2 时序验证。
4. **自动心房感知设置**：更新 A3/A4 滤波和设置流程；综述转述首次随访手动编程需求减少超过 50%。

这些段落的底层数据多处明确标为 Medtronic unpublished data。M20 是没有新临床数据的叙述性综述，因此上述内容用于工程分析，不构成 AV2 临床优效证据。

## 旧型号证据不外推

- P150033B 的 744／725／719 和 6 个月 adequate PCT 292/297＝98.3% 属于 2016 年 legacy Micra TPS，不是 AV2 结果。
- M21（PMC10936979）的 11 人专家编程共识只适用于 MC1AVR1，文中明确 AV2 未被讨论。旧型号建议关闭 Auto A3 Threshold，不能直接套到已有 Auto+ A3 的 AV2。
- 当前 6 篇 AV2 精确型号出版物包括综述、建模和病例报告；尚未建立大型随机或长期对照临床结局。NCT07356505 与 NCT07344961 的注册状态不等于结果。

## 规格、寿命与上市后口径

- 官方订购信息：0.8 mL、1.75 g、25.9 mm、6.7 mm／20.1 Fr；电池为 Lithium-hybrid CFx silver vanadium oxide。
- 官方性能页另列 Volume 1 cc，与 0.8 mL 保留冲突；寿命按振幅和负载分档，不能把最佳设置写成所有患者的实测寿命。
- M20 另转述 AV2 预测中位寿命 15.6 年、旧 AV 10.8 年，底层同样是厂商未发表模型。
- MAUDE 3,438 是 2026-12-19/20 的 `Micra AV2` 品牌查询快照，不是 MC2AVR1 单 UDI 故障率；Death 是报告类型，不是因果裁定。
- Z-2127-2025／Z-2128-2025 是 SmartSync 软件显示更正，组件含 Micra VR2 AV2 application D00U022，不是植入物本体召回。

## 数据与阅读

- [20 分钟深读](deep-read-20min.md)
- [中文专业出版稿](publication-v1-zh.md)
- [适应证与规格状态](ifu-specs.md)
- [临床证据状态](clinical-evidence-status.md)
- [产品主档](../../data/flagship/02-MICRA-AV2.json)
- [研究包](../../data/flagship/02-MICRA-AV2.research-package-v1.json)
- [研究与复现说明](../../../research/phase-ii-agent02/README.md)

## 待补

S161 批准信／SSED、完整 IFU 与 MRI 手册、AV2 算法独立临床验证、MC2AVR1 UDI/REF 级 MAUDE 审计、SmartSync 修复版本、专利、同口径竞品和 US/OUS 配置。
