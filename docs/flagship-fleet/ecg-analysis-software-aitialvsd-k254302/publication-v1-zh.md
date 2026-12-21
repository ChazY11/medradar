# ECG Analysis Software (AiTiALVSD) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
AiTiALVSD 是一款利用人工智能算法、基于 12 导联心电图数据辅助诊断左心室收缩功能障碍（LVSD，定义为 LVEF ≤40%）的软件。该软件仅分析 12 导联心电图，输出 High 或 Low 二分类结果，供合格临床医生结合其他临床信息解读。

## 预期用途
用于在专业医疗机构中由合格临床医生使用，基于 12 导联心电图数据评估成人 LVSD（LVEF ≤40%），结果可辅助临床决策，但须与其他临床数据结合使用，不得作为临床诊断的唯一依据。

## 技术说明
基于深度学习神经网络（含 transformer 自注意力机制）的监督学习模型，仅分析 12 导联心电图数据，输出 High 或 Low 二分类结果；输入心电图数据需以 XML 格式上传，结果及关联心电图数据可保存为 HL7 aECG XML、JPG 或 DICOM 格式。

## 关键参数
- LVEF 阈值：40 %（LVSD 定义为左心室射血分数小于或等于 40%）
- 训练数据集患者数：148,624 patients（训练数据集包含约 148,624 名患者）
- 训练数据集心电图数：400,339 ECGs（训练数据集包含 400,339 份心电图）
- 性能研究患者数：22,101 patients（美国回顾性性能研究纳入 22,101 名患者）
- 性能研究心电图样本数：22,101 ECG samples（性能研究心电图样本数为 22,101）
- 性能研究年龄范围：18, 106 years（性能研究患者年龄最小 18 岁、最大 106 岁）
- 观察到的 LVSD 患病率：10.5 %（美国临床研究中观察到的 LVSD 患病率）

## 组成部分
- 当前公开摘要未列明可核验部件。

## 原始依据
- [K254302 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k254302.pdf)（C）
- [openFDA 510(k) K254302 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K254302%22&limit=1)（C）
- [openFDA UDI 查询 ECG Analysis Software (AiTiALVSD)](https://api.fda.gov/device/udi.json?search=ECG+Analysis+Software+(AiTiALVSD))（C）
- [openFDA 召回查询层（K254302）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K254302%22&limit=5)（C）
- [openFDA MAUDE查询层（K254302）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K254302%22&limit=3)（C）

## 未知与边界
- 文本未提供总体敏感性、特异性等完整性能指标数值。
- 文本未列出软件的具体组件或模块清单。
- 文本未提供训练数据集中种族、民族和 BMI 信息（标注为 Not collected）。
- 文本未说明软件运行所需的硬件或操作系统要求。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
