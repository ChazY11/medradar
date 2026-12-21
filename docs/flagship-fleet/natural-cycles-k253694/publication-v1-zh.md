# Natural Cycles — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
本文件为 Natural Cycles（K253694）的 510(k) 许可函及摘要节选，产品为用于避孕的软件应用（21 CFR 884.5370，II 类，产品代码 PYT）。该应用为独立软件，供 18 岁及以上女性监测生育力，可用于避孕或备孕。摘要还描述了更新后的混合算法（统计算法、机器学习算法与决策引擎）及其与 predicate 的临床验证比较。

## 预期用途
独立软件应用，供 18 岁及以上女性监测生育力，可用于预防妊娠（避孕）或计划妊娠（备孕）。

## 技术说明
更新后的算法由三部分组成：统计算法、机器学习算法和决策引擎。所有数据先由统计算法处理，机器学习算法利用用户记录的数据及统计算法输出估计排卵和月经概率，决策引擎作为监督层决定采用哪个输出。机器学习模型为“locked”，相同输入产生相同输出，不随使用改变。

## 关键参数
- 训练集用户占比：70 %（机器学习模型训练数据划分。）
- 验证集用户占比：10 %（机器学习模型训练数据划分。）
- 测试集用户占比：20 %（机器学习模型训练数据划分。）
- 平均绿日比例非劣效界值：3.5 %（临床验证中平均绿日比例的非劣效界值。）

## 组成部分
- Statistical Algorithm：此前版本 Natural Cycles 应用使用的算法，首先处理所有数据。
- Machine Learning Algorithm：利用用户记录的数据及统计算法输出估计排卵和月经概率。
- Decision Engine：结合统计算法与机器学习算法输出，作为监督层决定特定用户和周期采用哪个输出。

## 原始依据
- [K253694 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k253694.pdf)（C）
- [openFDA 510(k) K253694 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K253694%22&limit=1)（C）
- [openFDA UDI 查询 Natural Cycles](https://api.fda.gov/device/udi.json?search=Natural+Cycles)（C）
- [openFDA 召回查询层（K253694）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K253694%22&limit=5)（C）
- [openFDA MAUDE查询层（K253694）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K253694%22&limit=3)（C）

## 未知与边界
- 未提供完整的临床验证结果数值（如各 KPI 的具体点估计和置信区间）。
- 未提供台架测试或软件验证的详细结果。
- 未提供 PCCP 的完整内容及具体验收标准。
- 未提供设备的具体版本号或发布日期。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
