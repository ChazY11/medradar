# RX-1 Sleep — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
RX-1 Sleep 是一种软件即医疗器械（SaMD），为基于云的算法，分析由两款 FDA 已批准设备（Rhythm Express RX-1 mini 与 Viatom 脉搏血氧仪）提供的输入，用于辅助评估成人疑似睡眠呼吸暂停的睡眠相关呼吸障碍。该软件输出生物物理参数并生成综合睡眠报告，供医疗专业人员审阅。

## 预期用途
在医疗专业人员指导下使用，用于辅助评估成人疑似睡眠呼吸暂停的睡眠相关呼吸障碍；所提供生物物理参数被记录并存储以供医疗专业人员查看。

## 技术说明
RX-1 Sleep 是驻留在 RS-1 服务器上的云端算法，分析来自 RX-1 mini（胸戴式，采集 ECG、心律及三轴加速度计活动数据）和 Viatom 脉搏血氧仪（记录 SpO2）的数据；包含两个非 AI 设备软件功能，采用传统信号处理技术进行呼吸努力估计和睡眠姿势检测，且不与 AI 功能交互。

## 关键参数
- AHI≥5（3% 血氧下降）灵敏度：86.63 %（AHI 阈值 ≥5、3% 血氧下降标准下的灵敏度，95% CI (82.67%, 89.97%)。）
- AHI≥15（4% 血氧下降）灵敏度：88.54 %（AHI 阈值 ≥15、4% 血氧下降标准下的灵敏度，95% CI (80.42%, 94.14%)。）
- AHI≥30（4% 血氧下降）特异度：97.51 %（AHI 阈值 ≥30、4% 血氧下降标准下的特异度，95% CI (95.59%, 98.75%)。）
- 姿势检测准确度（ITT）：94.7 %（姿势终点 ITT 人群（n=17）准确度 94.7% (94.6-94.8)。）
- 呼吸努力估计准确度（ITT）：89.1 %（呼吸终点 ITT 人群（n=27）准确度 89.1% (88.5-89.8)。）

## 组成部分
- RX-1 mini：胸戴式设备，采集 ECG、心律信息及三轴加速度计活动数据，通过蜂窝或 Wi-Fi 连接上传至 RS-1 服务器。
- 脉搏血氧仪：按指示佩戴，记录患者睡眠时动脉血红蛋白功能性氧饱和度（SpO2），通过安全蓝牙链路将数据传输至 RX-1 mini。
- RS-1 服务器：云端服务器，RX-1 Sleep 驻留其上并输出综合睡眠报告。
- Operator Portal：呈现 RX-1 Sleep 输出及完整披露信号，供合格医疗专业人员审阅。

## 原始依据
- [K253148 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253148.pdf)（C）
- [openFDA 510(k) K253148 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253148%22&limit=1)（C）
- [openFDA UDI 查询 RX-1 Sleep](https://api.fda.gov/device/udi.json?search=RX-1+Sleep)（C）
- [openFDA 召回查询层（K253148）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253148%22&limit=5)（C）
- [openFDA MAUDE查询层（K253148）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253148%22&limit=3)（C）

## 未知与边界
- 文本未提供 RX-1 Sleep 算法的具体模型结构、训练数据或版本信息。
- 文本未提供软件验证测试的具体结果数值。
- 文本未提供姿势与呼吸努力研究的详细人群特征及置信区间说明。
- 文本未提供与 NightOwl 参考设备比较的具体数值结果。
- 文本未提供网络安全或人因工程测试的具体结果。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
