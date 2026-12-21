# Sine Monitoring Parkinsons Disease Tremor Dyskinesia Apple Watch (SMPDTDAW) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
SMPDTDAW 是一款软件应用，使用 Apple 的 MM4PD 工具包从 Apple Watch 传感器数据中得出帕金森病震颤和异动症的概率评分，并将处理后的数据上传至 Nordic Kinetics 云平台。该器械为 II 类震颤传感器（21 CFR 882.1950），产品代码 GYD、NXQ。

## 预期用途
用于量化运动障碍症状（包括震颤和异动症）的运动学特征，适用于 45 岁及以上、患有轻度至中度帕金森病的成人。

## 技术说明
利用 Apple Watch 上经临床验证的 MM4PD 工具包分析传感器数据，得出帕金森病震颤和异动症的概率评分，并通过 Apple Watch 的互联网连接将处理后的数据上传至 Nordic Kinetics 云平台。

## 关键参数
- 自动化单元测试总数：547 tests（四个软件组件共 547 项自动化单元测试全部通过。）
- 分类记录数：16,050 records（16,050 条分类记录全部接收，无重复、无损坏。）
- 离线间隔：four hours（在超过四小时的故意离线间隔内未发生数据丢失。）
- 震颤假阳性率：0.25 %（老年非帕金森病对照者 43,300 小时全天数据中的中位震颤假阳性率。）
- 异动症假阳性率：2.0 %（老年对照者中的中位异动症假阳性率。）
- 震颤位移与动作捕捉参考的相关性：0.98（智能手表震颤位移与动作捕捉参考的相关性。）

## 组成部分
- Apple Watch Companion：Apple Watch 配套软件组件，自动化单元测试 10/10 通过。
- Phone Application：手机应用组件，自动化单元测试 48/48 通过。
- Web Application：网页应用组件，自动化单元测试 15/15 通过。
- Cloud Platform API：云平台 API 组件，自动化单元测试 474/474 通过。

## 原始依据
- [K253055 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253055.pdf)（C）
- [openFDA 510(k) K253055 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253055%22&limit=1)（C）
- [openFDA UDI 查询 Sine Monitoring Parkinsons Disease Tremor Dyskinesia Apple Watch (SMPDTDAW)](https://api.fda.gov/device/udi.json?search=Sine+Monitoring+Parkinsons+Disease+Tremor+Dyskinesia+Apple+Watch+(SMPDTDAW))（C）
- [openFDA 召回查询层（K253055）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253055%22&limit=5)（C）
- [openFDA MAUDE查询层（K253055）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253055%22&limit=3)（C）

## 未知与边界
- 文本未提供器械的具体尺寸、重量或硬件规格。
- 文本未提供除 MM4PD 算法外的其他性能指标或阈值细节。
- 文本未提供上市后监测或真实世界性能数据。
- 文本未提供与 Apple Watch 型号兼容性的具体列表。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
