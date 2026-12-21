# 4DM — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
4DM 是 INVIA, LLC 的软件类医疗器械（SaMD），用于对核医学、PET、CT、MR 及混合影像数据进行处理、审阅、定量分析与临床报告。它仅作为视觉与定量辅助工具，不提供诊断或治疗建议。该器械为已上市 predicate 器械 Corridor4DM 的更新版本，并包含多项可选深度学习功能。

## 预期用途
4DM 是由医疗专业人员使用的软件应用，用于分析和报告核医学、PET、CT、MR 及混合患者研究，以支持其对患者心脏健康的评估。

## 技术说明
4DM 可处理、审阅并定量分析核医学、PET、CT 和 MR 患者研究，显示静态、全身、动态、门控平面、标准非门控 ECT、ECG 门控 ECT 及动态 ECT 图像。软件还包含可选深度学习功能，包括 DLAC、Sarcoid-DL、CT-DL 和 MBF-DL。

## 关键参数
- 当前公开 510(k) Summary 未提供可逐字核验的数值参数。

## 组成部分
- DLAC：用于 SPECT 心肌灌注显像的深度学习衰减校正算法。
- Sarcoid-DL：用于心脏 PET 代谢显像的深度学习左心室分割算法。
- CT-DL：用于从 CT 图像中分离心脏的深度学习算法。
- MBF-DL：用于生成心脏容积血流图像的深度学习功能。

## 原始依据
- [K260879 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k260879.pdf)（C）
- [openFDA 510(k) K260879 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K260879%22&limit=1)（C）
- [openFDA UDI 查询 4DM](https://api.fda.gov/device/udi.json?search=4DM)（C）
- [openFDA 召回查询层（K260879）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K260879%22&limit=5)（C）
- [openFDA MAUDE查询层（K260879）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K260879%22&limit=3)（C）

## 未知与边界
- 文本未提供具体性能数值、测试结果或定量指标。
- 文本未提供深度学习训练数据库的具体内容或规模。
- 文本未提供软件版本号、运行环境或硬件要求。
- 文本未提供临床研究数据，且明确说明无需临床数据。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
