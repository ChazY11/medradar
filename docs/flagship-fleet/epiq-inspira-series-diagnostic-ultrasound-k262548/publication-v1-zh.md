# EPIQ Inspira Series Diagnostic Ultrasound System; Affiniti Series Diagnostic Ultrasound System — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
本文件为 EPIQ Inspira 系列与 Affiniti 系列诊断超声系统的传统 510(k) 摘要，新增仅软件功能 2D Auto LA，用于成人经胸超声心动图中左心房容积与应变的自动/半自动量化。系统在硬件平台、软件架构、成像模式与基本工作原理上与 predicate 相同，2D Auto LA 整合了 AutoMeasure 与 AutoStrain LA 的功能。

## 预期用途
诊断超声成像与人体流体流动分析；EPIQ 系列可在诊所、医院及临床即时点用于患者诊断，与 Philips EchoNavigator 集成时可在同时使用实时 X 射线与实时超声引导的心血管疾病治疗中辅助介入医师和外科医师进行图像引导。

## 技术说明
2D Auto LA 是 AI 辅助、非自适应（锁定）算法，基于心尖四腔（A4C）与心尖两腔（A2C）视图提供双平面左心房应变与容积测量；所有输出需用户审核、编辑并接受后方可用于临床，用户可回退至手动操作。

## 关键参数
- LA ESV 预设接受标准：±46 %（双平面左心房舒张末期容积的一致性预设接受标准。）
- LASr ED 预设接受标准：±28 %（双平面左心房舒张末期应变储备的一致性预设接受标准。）
- 双平面 LA ESV 一致性下限：−11.10 %（Bland-Altman 分析中双平面 LA ESV 的一致性下限。）
- 双平面 LA ESV 一致性上限：21.97 %（Bland-Altman 分析中双平面 LA ESV 的一致性上限。）
- 双平面 LASr ED 一致性下限：−5.99 %（Bland-Altman 分析中双平面 LASr ED 的一致性下限。）
- 双平面 LASr ED 一致性上限：11.05 %（Bland-Altman 分析中双平面 LASr ED 的一致性上限。）
- 研究纳入的 TTE 检查数：217 examinations（回顾性临床性能研究纳入的成人受试者经胸超声心动图检查数。）
- LA ESV 分析子集例数：170 examinations（纳入 LA ESV 分析的检查数。）

## 组成部分
- 2D Auto LA：仅软件功能，AI 辅助的心脏超声量化工具，整合 AutoMeasure 与 AutoStrain LA 功能。
- AutoMeasure (K253595)：predicate 功能，可自动测量包括左心房容积在内的心脏结构。
- AutoStrain LA (K190913)：predicate 功能，提供基于斑点追踪的左心房应变分析。

## 原始依据
- [K262548 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k262548.pdf)（C）
- [openFDA 510(k) K262548 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K262548%22&limit=1)（C）
- [openFDA UDI 查询 EPIQ Inspira Series Diagnostic Ultrasound System; Affiniti Series Diagnostic Ultrasound System](https://api.fda.gov/device/udi.json?search=EPIQ+Inspira+Series+Diagnostic+Ultrasound+System;+Affiniti+Series+Diagnostic+Ultrasound+System)（C）
- [openFDA 召回查询层（K262548）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K262548%22&limit=5)（C）
- [openFDA MAUDE查询层（K262548）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K262548%22&limit=3)（C）

## 未知与边界
- 文本未提供 2D Auto LA 的具体算法细节或训练数据信息。
- 文本未提供临床研究中各亚组的具体样本量或统计结果。
- 文本未提供换能器型号清单或声输出具体数值。
- 文本未提供软件版本号或上市后监测计划。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
