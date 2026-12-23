# FLAGSHIP-001-12 · Philips IntelliVue MX430 模块化患者监护仪

> 新建研究档：2026-12-23。现有 8 条来源、16 项关键参数、2 篇精确型号台架论文。866061 与 UDI 已锁定，Rev.M.0、X3 与 M.04.00-149 分层记录。线上页面与 PDF 未生成，未部署生产。

## 精确身份与版本

- 型号：866061；UDI-DI：00884838057562；Product Code MWI。
- K161531：Rev.M.0 的 Alarm Advisor 与可配置 QRS 音源。Alarm Advisor 支持试用限值和查看既有违规，不自动推荐或修改限值。
- K182979：覆盖 MX430 与 X3 平台，不能把 X3 或 MX850 的变化直接归到论文配置。
- 论文受试软件为 M.04.00-149，不能把 Rev.M.0、X3 或 MX850 的功能直接套用。
- MAUDE 事件页中的 K090785 是另一 MRI 监护系统，不作为 MX430 专属清除依据。

## 论文：VT 与假报警

受试设置为 QRS threshold 0.15 mV、ASY delay 最大 4 s、VT rate 100 bpm、VT length 6 PVCs。

- VT 检出 43/57，约 75.4%，14 次未检出。
- 高优先级假报警 304 次／205 患者小时＝1.48／h。
- 分型：VT 5、VF/VT 1、NSVT 117、AVR 180、Asystole 1、VRUN 0。
- 同步 ECG 回放，GE 资助并存在作者利益关系。结果只限 M.04.00-149，不是 MX850 或真实临床结局。

## NIBP 台架研究

MX430 的测定时间为 48.88±3.03 s，中位数 50.56 s［45.38–50.70］。30 mmHg 收缩压和 240 bpm 各有一次失败。

研究只评价能否出值和速度，不评价准确性。每型号一台、仿真、GE 资助且数据未公开，不能把结果写成测量误差或全部 MX430 的临床可靠性。

## 第三方规格候选

第三方售后页列出：12 英寸 1280×800、最多 6 波形、约 6.6 kg（含电池）、<70 W、0–40°C、15–95%RH、IP21、fanless、DVI-I/Ethernet/USB 2.0、MMS/X2 与可选电池。它们只作 D 级候选，不冒充 Philips 原始 IFU。

## 召回与 MAUDE

Z-3249-2024 涉及 545 台，仅限 2024-04-26 后出货的 MX400–550。接地螺栓断裂导致接地丧失，FDA determined cause 为 Nonconforming Material/Component。该召回是制造/组件批次问题，不是所有 M.04.00-149 或软件问题。

openFDA 品牌快照 total=23。一个扬声器个案确认 iv2-flex mechasy loudspeaker assembly 缺陷并更换，事件时未用于患者，无不良事件报告。总数和个案都不是故障率，仍需按 UDI 和软件版本逐条复核。

## 数据与阅读

- [20 分钟深读](deep-read-20min.md)
- [中文专业出版稿](publication-v1-zh.md)
- [产品主档](../../data/flagship/12-PHILIPS-MX430.json)
- [研究包](../../data/flagship/12-PHILIPS-MX430.research-package-v1.json)
- [媒体索引](../../data/flagship/12-PHILIPS-MX430.media-index.json)
- [研究与复现说明](../../../research/phase-ii-agent02/README.md)

## 待补

M.04.00-149 原始 IFU、发布说明和全部设置；受试序列号、导联、附件和原始事件；多台 NIBP 准确度验证；Rev.M.0/X3 实际变更；UDI 版本级 MAUDE、召回序列映射、专利和同口径竞品。
