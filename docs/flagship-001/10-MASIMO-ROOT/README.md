# FLAGSHIP-001-10 · Masimo Root 9695 多参数患者监护平台

> 证据升级：2026-12-23。精确目标为 Root 9695（NIBP＋Temperature）。研究分支有 10 条来源、19 项关键参数。线上页面与 PDF 仍是此前版本。

## 精确配置

- 制造商：Masimo Corporation。
- 型号：9695；UDI-DI：00843997011907 / 00843997013666。
- 内置：无创血压（NIBP）与温度。
- 不默认内置：SpO2、SpCO、SpMet、SpHb、RRa、CO2/麻醉气体、EEG/PSI。
- 外接来源：Radical-7、Radius-7、ISA/MOC-9、SedLine MOC-9。
- FDA：K142394（2014-11-25）与 K151644（2016-02-12）原始文件均已读取。
- UDI 标签未包含 MRI Safety 信息；这不是 MR Safe 证明。非无菌、非一次性、Rx。

## 监管演进不是一条模糊产品线

- **K140188 → K142394**：K142394 的直接 predicate 是 K140188，新增可连接 Radius-7；保留 Radical-7、ISA、SedLine 与 Patient SafetyNet 网络能力。
- **K142394 → K151644**：新增内部温度与 NIBP 模块，并将相应患者应用部分连接到 Root。
- K151644 另给出技术来源：温度模块对应 Welch Allyn Spot Ultra/LXi（K101680）；NIBP 模块对应 Zoll R Series（K090989）。既有模块整合不等于 Root 获得这些平台的全部功能或临床证据。

## 主机、模块、传感器和软件分开

- Root 是用户界面、显示、模块控制和网络 pass-through；断开模块后，相应测量不再显示。
- SpO2 等由 Radical-7 或 Radius-7 提供；CO2 与 EEG/PSI 分别由 ISA 和 SedLine/MOC-9 提供。
- 厂商目录镜像列出 SedLine 9513、RD SedLine patient cable 4298 等部件候选；当前订单与最新地区兼容清单仍需核对。
- Sketch 9899 用于网络配置；Trace 9853 用于数据下载/报告，需要激活且许可一年；Trace Renewal 4330 用于续期。目录不能证明波形完整性、数据格式或当前版本兼容。

## 系统用途不能从模块外推

K142394 允许 ISA CO2 模块本身用于道路救护车，但 K151644 与 Root 手册限制 Root＋ISA 系统组合不用于道路救护车。模块能力与系统标签必须分开；院前/转运验证要按整个系统组合进行。

## 规格与版本差异

- 显示：10.1 英寸、1280×800、24-bit RGB、多点 P-Cap。
- 接口：Ethernet 10/100 ×1、Nurse Call ×1、MOC-9 ×3、USB 2.0 ×2、Iris ×4、NIBP ×1、Temperature ×1。
- 电源：100–240 VAC、47–63 Hz、180 VA max；10.8 V Li-ion，约 4 小时续航，最长充电 4 小时。
- 环境：手册工作 10–40°C、储运 −20–50°C；K151644 另列 0–50°C 工作。
- 宣传册另列 65 W max 与 <8 lb（3.63 kg）；K151644 列 3.37 kg。180 VA 与 65 W 不是同一单位，3.37 与 3.63 kg 也需按版本/附件澄清，不能合并成单一“准确值”。

## 证据与风险边界

- K142394 和 K151644 均未以临床试验支持 Root 平台的实质等同；模块性能不等于 Root 整机临床结局。
- MAUDE 245 条混合多个 Root 配置，不是 9695 的故障率；Death 报告类型不等于因果裁定。
- openFDA 召回查询无匹配只是已执行查询的阴性，不证明全球无召回。
- PubMed 的 Root 查询会被扩展到 plant roots；这些血氧/可穿戴研究不能自动归到 Root 平台。

## 数据与阅读

- [20 分钟深读](deep-read-20min.md)
- [中文专业出版稿](publication-v1-zh.md)
- [产品主档](../../data/flagship/10-MASIMO-ROOT.json)
- [页级研究包](../../data/flagship/10-MASIMO-ROOT.research-package-v1.json)
- [研究与复现说明](../../../research/phase-ii-agent02/README.md)

## 待补

9695 实际订单、软件版本、地区与随附物料；外接模块最新 IFU 和独立临床证据；规格差异澄清；产品级专利、同口径竞品与 MAUDE 配置级审计。
