# AI Contouring (VA10A) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
AI Contouring（VA10A）是一款后处理软件，使用基于深度学习的算法自动勾画 CT 和 MR 结构，包括已知（已诊断）的脑转移灶。生成的轮廓可作为放射治疗计划临床工作流程的输入，并须与治疗计划系统等适当软件配合使用以审核、编辑和接受轮廓。

## 预期用途
AI Contouring 是一款后处理软件，旨在使用基于深度学习的算法自动勾画 CT 和 MR 结构，包括已知（已诊断）的脑转移灶。生成的轮廓可作为放射治疗计划临床工作流程的输入；必须与治疗计划系统和交互式勾画应用等适当软件配合使用，以审核、编辑和接受轮廓。输出供合格且受过培训的医疗专业人员使用。

## 技术说明
AI Contouring 是基于深度学习的模块化系统，包含 CT 自动勾画模块（使用解剖标志检测和 DI2IN 分割）和 MR 自动勾画模块（含四个独立模型：脑转移灶 T1wPost MR、脑危及器官、盆腔危及器官 T1 加权、盆腔危及器官 T2 加权）。各模型在大型多样化数据集上训练，并针对跨成像模态和患者人群的高准确性与泛化性进行优化。

## 关键参数
- 当前公开 510(k) Summary 未提供可逐字核验的数值参数。

## 组成部分
- CT Autocontouring Module：使用解剖标志检测和 DI2IN 分割识别并勾画 CT 图像中的结构。
- MR Autocontouring Module：包含四个独立模型：脑转移灶（T1wPost MR）、脑危及器官、盆腔危及器官（T1 加权）、盆腔危及器官（T2 加权）。

## 原始依据
- [K261306 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k261306.pdf)（C）
- [openFDA 510(k) K261306 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K261306%22&limit=1)（C）
- [openFDA UDI 查询 AI Contouring (VA10A)](https://api.fda.gov/device/udi.json?search=AI+Contouring+(VA10A))（C）
- [openFDA 召回查询层（K261306）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K261306%22&limit=5)（C）
- [openFDA MAUDE查询层（K261306）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K261306%22&limit=3)（C）

## 未知与边界
- 文本未提供具体的分割准确性数值（如 Dice、ASSD 结果）。
- 文本未提供临床验证的具体样本量或研究结果数据。
- 文本未列出具体的硬件/软件运行环境要求或系统配置。
- 文本未提供具体的性能测试通过标准或阈值。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
