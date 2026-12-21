# Ceribell Neurology Review Software — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Ceribell Neurology Review Software 是 Ceribell, Inc. 的 II 类脑电图设备（21 CFR 882.1400，产品代码 OMB、OLT），用于审阅、监测和分析头皮电极 EEG 记录，并辅助神经科医生评估 EEG。该软件包含 Artifact Reduction 与 Epileptiform Abnormality Detection 两个组件，后者适用于至少一岁的患者。

## 预期用途
用于审阅、监测和分析由使用头皮电极的脑电图（EEG）设备采集的 EEG 记录，并辅助神经科医生评估 EEG；由合格临床执业人员使用并运用专业判断。

## 技术说明
文本仅说明该软件包含 Artifact Reduction 与 Epileptiform Abnormality Detection 两个组件，并进行了软件验证与确认测试；未描述具体算法或工作原理。

## 关键参数
- Artifact Reduction 验证数据集记录数：120 EEG recordings（Artifact Reduction 模块使用来自三个地理分布不同的临床站点的 120 份 EEG 记录进行验证。）

## 组成部分
- Artifact Reduction：用于减少 EEG 记录中的伪影；不移除全部伪影信号，可能改变代表脑活动的部分波形。
- Epileptiform Abnormality Detection：用于标记患者既往采集的 EEG 记录中可能与癫痫样异常对应的片段，以辅助合格临床执业人员评估 EEG 波形；适用于至少一岁的患者。

## 原始依据
- [K260998 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k260998.pdf)（C）
- [openFDA 510(k) K260998 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K260998%22&limit=1)（C）
- [openFDA UDI 查询 Ceribell Neurology Review Software](https://api.fda.gov/device/udi.json?search=Ceribell+Neurology+Review+Software)（C）
- [openFDA 召回查询层（K260998）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K260998%22&limit=5)（C）
- [openFDA MAUDE查询层（K260998）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K260998%22&limit=3)（C）

## 未知与边界
- 未提供 Artifact Reduction 与 Persyst 比较的具体 SNR 改善和波形失真数值结果。
- 未提供 Epileptiform Abnormality Detection 组件的临床性能数据或验证结果。
- 未描述软件的具体算法、输入输出或用户界面细节。
- 未提供软件验证与确认测试的具体内容或结果。
- 未提供设备的具体硬件组成或与 EEG 设备的连接方式。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
