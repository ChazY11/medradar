# ReVISION 2 — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
ReVISION 2 是 Argus Cognitive 的临床软件包，用于基于三维超声心动图数字医疗数据对右心室（RV）结构与功能进行审阅、量化和报告。其预期用途与适应证是主要 predicate（TomTec-Arena TTA2）的子集，仅针对成人右心室。文本称其与 predicate 实质等同，未进行临床测试，依据非临床/分析验证。

## 预期用途
ReVISION 2 是临床软件包，设计用于基于三维超声心动图衍生的数字医疗数据对右心室（RV）结构与功能进行审阅、量化和报告；不用于阅读乳腺摄影图像。

## 技术说明
软件作为医疗器械（SaMD），从超声心动图数据生成三维表面模型，并由此模型导出形态与功能定量测量；使用机器学习算法自动生成三维表面模型，用户可编辑、接受或拒绝轮廓或解剖标志。ReVISION 2 可直接接受来自 GE 和 Philips 超声系统的 DICOM 文件并在内部生成三维 RV 表面模型，同时保留对 TomTec 系统 UCD 文件的向后兼容性。

## 关键参数
- 预期使用人群年龄下限：21 years（预期使用人群为成人（大于21岁），不用于21岁以下个体。）
- RVEF 绝对误差容限：5 %（独立46例外部队列分析验证显示 RVEF 准确度在5%绝对误差容限内。）
- 曲率相关性 r 值范围：0.63–0.80（曲率值与 FDA 已批准参考方法（Materialise 3-matic Medical, K060950）呈中至强相关，p < 0.05。）
- 外部验证队列样本量：46 subjects（分析验证使用独立46例外部队列。）

## 组成部分
- Outcome Report：结构化报告，呈现计算指标及正常范围比较。

## 原始依据
- [K251417 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k251417.pdf)（C）
- [openFDA 510(k) K251417 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K251417%22&limit=1)（C）
- [openFDA UDI 查询 ReVISION 2](https://api.fda.gov/device/udi.json?search=ReVISION+2)（C）
- [openFDA 召回查询层（K251417）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K251417%22&limit=5)（C）
- [openFDA MAUDE查询层（K251417）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K251417%22&limit=3)（C）

## 未知与边界
- 文本未提供 EDV 和 ESV 平均绝对误差的具体数值。
- 文本未提供曲率分析的具体指标定义或正常范围数值。
- 文本未提供软件版本、运行环境或硬件要求等详细信息。
- 文本未提供完整的非临床/分析验证方案与统计细节。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
