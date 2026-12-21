# ThinkSono Guidance — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
ThinkSono Guidance 由移动应用和仪表板组成，移动应用与兼容的超声扫描仪连接，分析 B 模式图像并指导操作者录制静脉压迫 cine-loop；远程合格临床医生通过仪表板评估 cine-loop 以判断 DVT。该设备作为数据采集工具，不生成诊断解释，所有临床决策仍由合格临床医生负责。

## 预期用途
作为辅助工具，帮助医疗专业人员在采集超声图像时获得实时指导；用于疑似下肢 DVT 患者的腿部血管成像，由非超声培训的操作者执行标准化压迫超声检查并获取 cine-loop 视频，随后由合格临床医生审阅。

## 技术说明
基于机器学习的算法对 B 模式超声图像进行实时采集指导，包括突出血管结构、提示扫描仪放置、筛查常见扫描缺陷并提示重录；cine-loop 传输给远程合格临床医生，按 ACEP 1–5 分级评估图像质量并在质量足够时评估静脉可压缩性。

## 关键参数
- 算法特异度：96% %（216 个视频压迫质量评估集上的台架结果。）
- 重录准确率：86% %（216 个视频压迫质量评估集上的台架结果。）
- 合格诊断图像质量比例：87.1% %（美国及美国以外数据的双变量荟萃分析结果。）
- 合并灵敏度：92.9% %（美国及美国以外数据的双变量荟萃分析结果。）
- 分诊特异度：57.8% %（美国及美国以外数据的双变量荟萃分析结果。）
- 优先排序特异度：97.1% %（美国及美国以外数据的双变量荟萃分析结果。）
- 操作者扫描时间中位数：5:24 minutes（美国及美国以外研究中的中位操作者扫描时间。）

## 组成部分
- ThinkSono Guidance Mobile App：与兼容超声扫描仪连接，分析 B 模式图像并指导操作者录制静脉压迫 cine-loop。
- ThinkSono Guidance Dashboard：供远程合格临床医生评估 cine-loop 以判断 DVT。

## 原始依据
- [K260338 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k260338.pdf)（C）
- [openFDA 510(k) K260338 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K260338%22&limit=1)（C）
- [openFDA UDI 查询 ThinkSono Guidance](https://api.fda.gov/device/udi.json?search=ThinkSono+Guidance)（C）
- [openFDA 召回查询层（K260338）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K260338%22&limit=5)（C）
- [openFDA MAUDE查询层（K260338）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K260338%22&limit=3)（C）

## 未知与边界
- 文本未提供设备的具体软件版本、算法模型细节或更新机制。
- 文本未提供完整的标签、禁忌证或警告信息。
- 文本未提供各临床亚组的具体样本量和置信区间细节。
- 文本未提供与兼容超声扫描仪连接的具体接口或数据安全要求。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
