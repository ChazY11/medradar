# SmartSpectra Vital Signs Monitor 1.0 — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
SmartSpectra Vital Signs Monitor 1.0 是一款仅软件的医疗器械（SDK），通过软件算法分析光学摄像头视频信号，估算脉率和呼吸率。该设备在 Samsung Galaxy S24 或 Apple iPhone 16 Pro 上运行，需处方使用，并由 Presage 培训人员静态安装于医院、诊所等场所。

## 预期用途
用于在健康个体与医疗专业人员常规互动（如常规体检）期间，对脉率和呼吸率进行非侵入性单次测量。系统通过固定安装的智能手机摄像头评估视频画面，适用于医院、诊所、普通护理或其他安全环境的入院和检查区域，需保持单张人脸在视野内并有专业医疗监督。仅限受过培训的医疗专业人员使用，不应用于未经培训的用户。

## 技术说明
该设备是软件即医疗器械（SaMD），使用软件算法分析基于光学摄像头的视频信号，以估算脉率和呼吸率。设备在 SmartSpectra Vital Signs 应用程序内运行，需保持操作系统更新至最新安全补丁，且不得越狱或修改。访问通过 Presage Technologies Mobile Device Manager (MDM) 服务控制。

## 关键参数
- 脉率 RMSE（Android，静息）：1.34 bpm（临床验证研究中，Android 在静息时间点的脉率均方根误差。）
- 脉率 RMSE（iPhone，静息）：1.52 bpm（临床验证研究中，iPhone 在静息时间点的脉率均方根误差。）
- 脉率 RMSE（Android，心率升高后）：1.51 bpm（临床验证研究中，Android 在心率升高后时间点的脉率均方根误差。）
- 脉率 RMSE（iPhone，心率升高后）：1.81 bpm（临床验证研究中，iPhone 在心率升高后时间点的脉率均方根误差。）
- 脉率 RMSE（Android，临床评估研究）：1.73 bpm（临床评估研究中，Android 的脉率均方根误差。）
- 脉率 RMSE（iPhone，临床评估研究）：1.77 bpm（临床评估研究中，iPhone 的脉率均方根误差。）
- 呼吸率接受标准：3.0 breaths/min（在8-26 breaths/min范围内，设备满足呼吸率接受标准。）
- 呼吸率偏差（合并数据）：0.03（合并 TV 和 EHR 方案数据后，设备与参考设备之间的偏差。）

## 组成部分
- SmartSpectra 软件应用程序（App）：设备验证并运行于其中的软件应用程序。
- Presage Technologies Mobile Device Manager (MDM) Service：控制对 SmartSpectra 设备的访问，确保宿主应用程序仅安装在已验证的硬件上并由预期用户群体使用。

## 原始依据
- [K254169 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k254169.pdf)（C）
- [openFDA 510(k) K254169 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K254169%22&limit=1)（C）
- [openFDA UDI 查询 SmartSpectra Vital Signs Monitor 1.0](https://api.fda.gov/device/udi.json?search=SmartSpectra+Vital+Signs+Monitor+1.0)（C）
- [openFDA 召回查询层（K254169）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K254169%22&limit=5)（C）
- [openFDA MAUDE查询层（K254169）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K254169%22&limit=3)（C）

## 未知与边界
- 文本未提供设备的详细算法原理或具体软件版本信息。
- 文本未提供完整的性能测试数据表或所有子组分析结果。
- 文本未提供临床研究中不良事件或安全性终点的详细数据。
- 文本未提供设备的具体尺寸、重量或硬件规格（除手机型号外）。
- 文本未提供与 predicate 设备差异的完整列表。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
