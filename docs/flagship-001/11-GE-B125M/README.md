# FLAGSHIP-001-11 · GE HealthCare B125M 模块化患者监护仪

> 新建研究档：2026-12-23。现有 8 条来源、15 项关键参数、1 篇精确型号台架论文。VSP4 美国身份与 VSP 3.0 论文配置严格分开。线上页面与 PDF 未生成，未部署生产。

## 当前美国身份

- 型号描述：B125M VSP4 ATO MODEL。
- Catalog：6160000-104；UDI-DI：00195278490247；510(k)：K242562。
- Product Code MHX；Rx；非无菌、非一次性。
- MRI：MR Unsafe，不是 MR Conditional。
- K213490 为平台起点；K242562 增加 E-BIS、麻醉设备连接、EWS、低优先级独立设置、定制通知、Venous Stasis、手势暂停、自动亮度与网络打印。Trim-knob 移除，显示不变。

## 论文证据只限 VSP 3.0

PMC11096657 的 B125M 使用 EK-Pro v14／VSP 3.0。厂商资料明确该版本不在美国销售且未获 510(k) 清除，因此不能把当前 VSP4 的注册身份套到论文上。

- 设置：Normal QRS threshold 约 0.3 mV、asystole delay 5 s、VT rate 100 bpm、VT length 6 PVCs。
- 检出：56/57 次 VT，约 98.2%；1 次未检出。
- 高优先级假报警：20 次，约 0.10／患者小时；VT 4、NSVT 11、AVR 3、Asystole 2，其余分类为 0。
- 暴露量按 20／0.10 反推约 200 患者小时，具体以原文为准。
- 研究为同步 ECG 回放，GE 资助并存在作者利益关系。结果不是临床结局，也不能证明 VSP4 性能。

## 物理、模块与环境

- 显示：12 英寸触控。
- 尺寸：280×312×175 mm；含电池、无模块时≤4.2 kg；IP22。
- 电源：100–240 V±10%、50/60 Hz、≤150 VA；充电<4 小时至 90%。
- 典型续航>4 小时，条件为 ECG、NIBP 15 分钟、SpO2、亮度 70%，不是全模块保证。
- 模块：单机框同时 3 个 e-modules，B1x5-F2 可再加 2 个；最多 12 波形、3×USB。
- 技术选项：EK-Pro v14、DINAMAP SuperSTAT、GE TruSignal／Masimo SET／Nellcor OxiMax，以及 CO2、麻醉气体、Entropy、NMT、cardiac output。可选不等于默认随附。

厂商资料写工作 5–40°C、储运 −20–60°C；UDI 写处理 5–35°C、储存 −20–70°C。保留口径差异，按目标版本 IFU 核实。

## 电池召回与 MAUDE

Z-0455-2026 为 Open, Classified，数量 7,408 台。部分电池失去保持电量和备电能力，可能中断监护；FDA determined cause 为 Component change control。召回涉及多型号和批次，不自动证明论文设备受影响，也不证明 VSP4 全部安全。措施包括使用非受影响电池、连接市电、使用前检查状态，并在运输中准备备用供电和替代评估方法。

openFDA 的 B125M 品牌查询快照 total=1：NIBP 低读数及不必要用药叙述，患者无伤害，厂商未复现且根因未确定。单条报告不是故障率，也不证明 VSP 3.0 或 VSP4 的整体可靠性。

## 数据与阅读

- [20 分钟深读](deep-read-20min.md)
- [中文专业出版稿](publication-v1-zh.md)
- [产品主档](../../data/flagship/11-GE-B125M.json)
- [研究包](../../data/flagship/11-GE-B125M.research-package-v1.json)
- [媒体索引](../../data/flagship/11-GE-B125M.media-index.json)
- [研究与复现说明](../../../research/phase-ii-agent02/README.md)

## 待补

论文设备序列号、完整附件与报警设置导出；VSP 3.0 地区 IFU 和 VSP4 独立算法验证；K242562 完整测试附件；UDI／REF／软件版本级 MAUDE 与召回受影响电池映射；专利和同口径竞品。
