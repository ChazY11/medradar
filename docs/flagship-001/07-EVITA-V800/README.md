# FLAGSHIP-001-07 · Dräger Evita V800 重症监护呼吸机

> 证据升级：2026-12-23。研究分支现有 14 条来源、26 项关键参数。线上页面与 PDF 仍是此前版本；本目录更新不代表已部署。

## 精确身份

- 制造商：Drägerwerk AG & Co. KGaA。
- 型号：Evita V800／8422500；UDI-DI：04048675542148；Product Code：CBK。
- 人群：成人、儿童及体重至少 0.4 kg 的新生儿；固定医院使用或院内转运；由受训医护人员操作。
- FDA：K222024（2023-05-16）与 K253647（2026-05-07）的原始 PDF 均已读取。
- UDI：MR Unsafe、非无菌、非一次性。

## 技术演进

- **K222024**：以 Infinity Acute Care System Workstation Critical Care（K093633）为 predicate；由 PC-based Cockpit 转向 Embedded Control Display，降低硬件复杂度；GS500 与 PS500 可作为选项。
- **K253647**：以 K222024 为 predicate，Servo-U（K180098）仅为减速流量参照。新增 VC 减速流量设置、分钟通气量报警来源、Autoset、驱动压程序、PEEP/FiO2 视图、NTP 与服务器触发更新。
- SmartCare/PS 从 Java 迁移至 MATLAB/Simulink，监管摘要称算法行为、报警、阈值和 IFU 不变。这是实现迁移，不是临床算法升级。
- PS500 LFP 电池更换周期由 4 年延至 6 年。维护周期不是单次续航；续航仍按是否配置 GS500 为 120/240 分钟。

## 通气与规格

- 容量模式：VC-CMV、VC-SIMV、VC-AC、VC-MMV。
- 压力模式：PC-CMV、PC-SIMV+、PC-SIMV、PC-AC、PC-APRV、PC-PSV。
- 自主呼吸支持：SPN-CPAP/PS、SPN-CPAP/VS、SPN-CPAP、SPN-PPS（可选）。
- 治疗：有创、NIV、O2 治疗。
- 显示：18.5 英寸、1366×768、16:9、玻璃面电容触摸。
- 电源：100–240 V、50/60 Hz；最大 300 W；通气+显示约 100 W；加 GS500 约 180 W。
- 电池：内部 NiMH 无/有 GS500 为 30/15 分钟；PS500 LFP 为 240/120 分钟。
- 重量：通气单元约 16.5 kg、显示约 7 kg、台车约 34 kg；标称约 58.5 kg，最大允许总重 150 kg。

## 四种流量不能混写

| 口径 | 公开值 | 位置 |
|---|---|---|
| 吸气设置 | 成人 2–120；儿童/新生儿 2–30 L/min | datasheet p2 |
| 性能最大吸气流量 | 180 L/min，BTPS | datasheet p5 Performance data |
| 波形显示 | Flow(t) −180 至 180 L/min | datasheet p5 Waveform displays |
| O2 治疗恒定流量 | 成人 2–80、儿童 2–30、新生儿 2–15 L/min | datasheet p3 |

180 L/min 不只是“波形误读”：性能上限与波形范围同时存在。参数模型必须保留 measurement domain 和配置条件。

## 风险与证据边界

- Z-1691-2021：软件设计召回涉及通气单元重启、FiO2 高/低报警错误和 SmartCare/PS 暂停撤机；18 台、Terminated，不等于事件未发生。
- 吸痰/预氧合期间分钟通气量与脱管报警停用，必须连续观察患者，并验证限时、显性状态和自动恢复。
- 新生儿模式需要新生儿流量传感器；使用呼气流量传感器会影响测量准确性。
- MAUDE 168 条为品牌级报告数，不是故障率，不与召回数相除。
- 精确 PubMed 检索未找到 Evita V800 型号级独立临床/算法验证；两次 510(k) 的实质等同均不等于临床优效。
- 官方产品页 18.3 英寸与 IFU/datasheet 18.5 英寸的差异保留，等待厂商澄清。

## 数据与阅读

- [20 分钟深读](deep-read-20min.md)
- [中文专业出版稿](publication-v1-zh.md)
- [产品主档](../../data/flagship/07-EVITA-V800.json)
- [页级研究包](../../data/flagship/07-EVITA-V800.research-package-v1.json)
- [研究与复现说明](../../../research/phase-ii-agent02/README.md)

## 待补

最新正式 IFU 与地区配置、SmartCare 独立性能研究、MAUDE 型号/UDI 级逐条裁定、产品级专利、竞品同口径矩阵，以及 18.3/18.5 英寸差异的厂商澄清。
