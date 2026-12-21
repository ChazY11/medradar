# CXRDetectAI — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
CXRDetectAI 是一款仅含软件的放射学计算机辅助分诊与通知软件，使用人工智能算法分析成人正位（AP/PA）胸部X线图像，识别胸腔积液和/或气胸等预设关键发现。软件将结果以“critical”或“routine”标记呈现于医院PACS/工作站，用于工作列表优先级排序，不改变阅读队列顺序或移除病例。

## 预期用途
设计用于检测并分类正位胸部X线图像中胸腔积液和/或气胸的存在，结果呈现在医院PACS或工作站中供受训专科医生优先审阅；若识别到任一预设关键发现，患者被标记为“critical”。

## 技术说明
基于人工智能的图像分析算法，自动接收医院PACS的胸部X线图像并分析提示胸腔积液和/或气胸的特征，将结果通知PACS/工作站；软件与标准诊疗解读流程并行运行，不提供主动警报，也不标记或突出图像特定区域。

## 关键参数
- 胸腔积液分类AUC：0.982（CXRDetectAI 胸腔积液分类性能，95% CI [0.975, 0.988]）
- 胸腔积液敏感度：96.4 %（CXRDetectAI 胸腔积液分类敏感度，95% CI [93.2%, 98.3%]）
- 胸腔积液特异度：93.8 %（CXRDetectAI 胸腔积液分类特异度，95% CI [91.5%, 95.6%]）
- 气胸分类AUC：0.979（CXRDetectAI 气胸分类性能，95% CI [0.968, 0.989]）
- 气胸敏感度：97.4 %（CXRDetectAI 气胸分类敏感度，95% CI [94.0%, 99.1%]）
- 气胸特异度：96.8 %（CXRDetectAI 气胸分类特异度，95% CI [95.1%, 98.0%]）
- 边缘设备胸腔积液平均处理时间：4.86 seconds（Edge Pipeline 对胸腔积液的平均性能时间，95% CI 4.80–4.92）
- 云管道胸腔积液平均处理时间：9.32 seconds（Cloud Pipeline 对胸腔积液的平均性能时间，95% CI 9.20–9.44）

## 组成部分
- 当前公开摘要未列明可核验部件。

## 原始依据
- [K253751 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253751.pdf)（C）
- [openFDA 510(k) K253751 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253751%22&limit=1)（C）
- [openFDA UDI 查询 CXRDetectAI](https://api.fda.gov/device/udi.json?search=CXRDetectAI)（C）
- [openFDA 召回查询层（K253751）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253751%22&limit=5)（C）
- [openFDA MAUDE查询层（K253751）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253751%22&limit=3)（C）

## 未知与边界
- 文本未列出具体硬件/软件组件清单。
- 文本未提供算法架构、训练数据集规模或模型细节。
- 文本未提供前瞻性临床研究或临床影响（如诊断时间缩短）数据。
- 文本未提供不同部署管道的硬件配置或网络要求。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
