# myAblation Guide (VC10A) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
myAblation Guide（版本 VC10A）是一款用于图像处理、2D/3D 可视化及多模态医学图像比较的软件应用，由终端用户通过工作站用户界面控制，具备 DICOM 连接或作为西门子 CT 扫描仪工作站上的集成版本。该应用用于辅助消融手术的准备与实施，包括消融靶区勾画、虚拟消融探针放置与消融区域勾画，并支持用户评估治疗。软件不用于诊断，也不用于预测消融体积或消融成功。

## 预期用途
用于图像处理、2D/3D 可视化及比较来自多种成像模态的医学图像；辅助消融手术的准备与实施，包括消融靶区勾画、虚拟消融探针放置与消融区域勾画，并支持用户评估治疗；仅可由受过培训的用户使用。

## 技术说明
软件由终端用户通过工作站用户界面控制，具备 DICOM 连接或作为西门子 CT 扫描仪工作站上的集成版本；支持 CT、MRI、CBCT 及 PET/CT 模态；半自动结构分割算法包括基于区域生长的肺病灶分割（非 AI）和基于随机游走的肾病灶及消融区分割。

## 关键参数
- 实性肺病灶分割 Dice 系数：0.74（内部测试中 83 个实性肺病灶的分割 Dice 值）
- 实性肺病灶分割灵敏度：0.98（内部测试中 83 个实性肺病灶的分割灵敏度）
- 亚实性肺病灶分割 Dice 系数：0.7（内部测试中 80 个亚实性肺病灶的分割 Dice 值）
- 亚实性肺病灶分割灵敏度：0.95（内部测试中 80 个亚实性肺病灶的分割灵敏度）

## 组成部分
- 当前公开摘要未列明可核验部件。

## 原始依据
- [K253264 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253264.pdf)（C）
- [openFDA 510(k) K253264 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253264%22&limit=1)（C）
- [openFDA UDI 查询 myAblation Guide (VC10A)](https://api.fda.gov/device/udi.json?search=myAblation+Guide+(VC10A))（C）
- [openFDA 召回查询层（K253264）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253264%22&limit=5)（C）
- [openFDA MAUDE查询层（K253264）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253264%22&limit=3)（C）

## 未知与边界
- 文本未提供肾病灶及消融区分割的具体性能指标数值（Dice 等）。
- 文本未提供临床研究数据。
- 文本未列出器械的具体组件/部件清单。
- 文本未提供软件版本更新验证确认的具体测试细节。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
