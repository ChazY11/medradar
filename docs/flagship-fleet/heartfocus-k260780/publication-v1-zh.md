# HeartFocus — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
HeartFocus 是一款放射学计算机辅助采集引导软件，在超声心动图检查中提供实时用户引导，帮助获取解剖学标准的诊断质量二维超声心动图切面。该软件作为兼容通用诊断超声系统的附件，由受过培训的医疗专业人员使用，支持 10 个标准切面的采集。软件完全离线运行，使用人工智能模拟超声技师在患者胸部定位探头及识别、记录诊断质量片段的能力。

## 预期用途
HeartFocus 软件旨在协助和引导医疗专业人员采集心脏超声图像，作为兼容通用诊断超声系统的附件，引导二维经胸超声心动图（2D-TTE）的采集，具体包括 10 个标准切面：胸骨旁长轴（PLAX）、主动脉瓣水平胸骨旁短轴（PSAX-AV）、二尖瓣水平胸骨旁短轴（PSAX-MV）、乳头肌水平胸骨旁短轴（PSAX-PM）、心尖四腔（A4C）、心尖五腔（A5C）、心尖二腔（A2C）、心尖三腔（A3C）、剑突下四腔（SC-4C）和剑突下下腔静脉（SC-IVC）。

## 技术说明
HeartFocus 使用人工智能（AI）模拟超声技师在患者胸部定位探头以及识别和记录诊断质量片段的能力。软件可连接超声系统以接收超声图像流，提供四项主要功能：实时引导（Live Guidance）、诊断质量切面检测（Diagnostic-Quality View Detection）、自动记录（Auto Record）和尽力记录（Best-Effort Record）。软件完全离线运行，无需云服务器，所有采集的医疗数据存储在移动设备本地。

## 关键参数
- 支持的超声心动图切面数量：10 views（HeartFocus 支持采集 10 个超声心动图切面。）
- 最低 iPhone 硬件要求 - 操作系统：17 iOS version（iPhone 硬件最低要求包括 iOS 17。）
- 最低 iPhone 硬件要求 - 处理器：A12 Bionic CPU（iPhone 硬件最低要求包括 Apple A12 Bionic CPU。）
- 可用性评估参与者数量：8 participants（总结性可用性评估纳入 8 名代表性新手参与者。）
- AI/ML 性能测试帧数：270,000 frames（AI/ML 性能测试使用约 270,000 帧。）
- 软件测试行覆盖率：76.19 %（软件和网络安全测试结果行覆盖率为 76.19%。）

## 组成部分
- HeartFocus 软件：放射学计算机辅助采集引导系统，作为兼容通用诊断超声系统的附件。
- 兼容的通用诊断超声系统：HeartFocus 软件作为其附件，软件可连接以接收超声图像流。
- 移动设备（iPhone/iPad）：软件运行的硬件平台，所有采集的医疗数据存储在移动设备本地。

## 原始依据
- [K260780 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k260780.pdf)（C）
- [openFDA 510(k) K260780 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K260780%22&limit=1)（C）
- [openFDA UDI 查询 HeartFocus](https://api.fda.gov/device/udi.json?search=HeartFocus)（C）
- [openFDA 召回查询层（K260780）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K260780%22&limit=5)（C）
- [openFDA MAUDE查询层（K260780）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K260780%22&limit=3)（C）

## 未知与边界
- 文本未提供 HeartFocus 软件的具体版本号以外的详细软件架构信息。
- 文本未提供 AI/ML 模型的训练数据集规模、来源或具体算法细节。
- 文本未提供与兼容超声系统连接的具体接口协议或兼容性列表（除 Butterfly iQ+ 和 iQ3 探头外）。
- 文本未提供 DICOM 传输的具体实现细节或兼容性验证结果。
- 文本未提供安全补丁 HEAF-1578 的具体加密算法或实现细节。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
