# FLAGSHIP-001-13 · Mindray ePM10 模块化患者监护仪

> 新建研究档：2026-12-23。现有 7 条来源、12 项关键参数、1 篇精确型号台架论文。V2 与当前 ePM 10M/12M/15M 分开。线上页面与 PDF 未生成，未部署生产。

## 精确身份与版本

- 型号：ePM 10；UDI-DI：06936415927196；Product Code MHX；MR Unsafe；非无菌、非一次性。
- K191769 为基础平台；PAWP 仅成人/儿科，C.O. 仅成人。
- K200015 与论文 V2 一致，决定日为 2020-06-08，增加新生儿心律失常适应证；非直升机运输、医院救护车或家庭使用。
- K260098 和当前 ePM 10M/12M/15M 为后续或并行配置，不能用当前家族参数解释 V2 论文结果。

## 论文：VT 与假报警

受试设置为 QRS threshold 0.15 mV、ASY delay 5 s、VT rate 100 bpm、VT length 6 PVCs。

- VT 检出 44/57，约 77.2%，13 次未检出。
- 高优先级假报警 324 次／205 患者小时＝1.58／h。
- 分型：VT 36、VF/VT 106、NSVT 173、AVR 0、Asystole 9、VRUN 0。
- 同步 ECG 回放，GE 资助并存在作者利益关系。结果只限 V2，不是 iPM12 或真实临床结局。

## 当前家族与规格边界

当前 ePM 10M/12M/15M 官方页面列出 3/5 导联 ECG、Masimo SpO2、NIBP、respiration、temperature、IP44 和插拔模块。它们是当前家族信息，不证明 V2 的模块、软件或报警性能。V2 原始 IFU 和完整物理规格仍待取得。

## MAUDE 查询

精确品牌查询无匹配。该结果只说明本次查询阴性，不证明无不良事件或召回，也不证明 V2 或其他版本安全。仍需按 UDI 和软件版本继续复核。

## 数据与阅读

- [20 分钟深读](deep-read-20min.md)
- [中文专业出版稿](publication-v1-zh.md)
- [产品主档](../../data/flagship/13-MINDRAY-EPM10.json)
- [研究包](../../data/flagship/13-MINDRAY-EPM10.research-package-v1.json)
- [媒体索引](../../data/flagship/13-MINDRAY-EPM10.media-index.json)
- [研究与复现说明](../../../research/phase-ii-agent02/README.md)

## 待补

V2 原始 IFU、发布说明和全部设置；受试序列号、导联、附件和原始事件；V2 与 K260098/ePM 10M 的实际技术变更；UDI 版本级 MAUDE、召回地区核对、专利和同口径竞品。
