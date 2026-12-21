# WatchPAT SW — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
WatchPAT SW 是一款软件，用于分析 WatchPAT 设备（WP300、WP1、WP400）记录的数据，并自动生成呼吸指数、睡眠分期、鼾声水平和体位。该软件在医疗专业人员指导下用于辅助诊断阻塞性和中枢性睡眠相关呼吸障碍。本次提交更新了睡眠分期和事件检测算法，并新增呼吸暂停指数（AI）和觉醒指数（ArI）两个输出。

## 预期用途
在医疗专业人员指导下使用，辅助诊断阻塞性和中枢性睡眠相关呼吸障碍。

## 技术说明
该软件为不进行持续学习的机器学习医疗器械（MLMD），对给定输入始终产生相同输出；输入信号与 predicate 相同，使用神经网络模型和其他分类器改进事件检测和睡眠分期算法。模型训练使用超过900例 WatchPAT 夜间研究数据，这些数据与实验室多导睡眠图（PSG）同步采集，并由经验丰富的睡眠实验室技术人员/医师手动评分作为监督学习参考。

## 关键参数
- AHI3% 灵敏度（TH≥15）：0.91（AHI3% 在阈值≥15时的灵敏度）
- AHI3% 特异度（TH≥15）：0.93（AHI3% 在阈值≥15时的特异度）
- AHI4% 灵敏度（TH≥15）：0.92（AHI4% 在阈值≥15时的灵敏度）
- AHI4% 特异度（TH≥15）：0.96（AHI4% 在阈值≥15时的特异度）
- RDI3% 灵敏度（TH≥15）：0.87（RDI3% 在阈值≥15时的灵敏度）
- RDI4% 灵敏度（TH≥15）：0.90（RDI4% 在阈值≥15时的灵敏度）
- AHIc3% 灵敏度（TH≥10）：0.88（AHIc3% 在阈值≥10时的灵敏度）
- AHIc4% 灵敏度（TH≥10）：0.93（AHIc4% 在阈值≥10时的灵敏度）

## 组成部分
- 当前公开摘要未列明可核验部件。

## 原始依据
- [K254042 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k254042.pdf)（C）
- [openFDA 510(k) K254042 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K254042%22&limit=1)（C）
- [openFDA UDI 查询 WatchPAT SW](https://api.fda.gov/device/udi.json?search=WatchPAT+SW)（C）
- [openFDA 召回查询层（K254042）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K254042%22&limit=5)（C）
- [openFDA MAUDE查询层（K254042）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K254042%22&limit=3)（C）

## 未知与边界
- 文本未列出软件的具体组件或模块清单。
- 文本未提供软件版本号或具体算法细节。
- 文本未提供临床研究中各输出的完整置信区间或样本量分层信息。
- 文本未说明软件运行所需的硬件平台或操作系统要求。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
