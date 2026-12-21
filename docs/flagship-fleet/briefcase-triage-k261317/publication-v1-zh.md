# BriefCase-Triage — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
BriefCase-Triage 是 Aidoc 的放射学计算机辅助分诊与通知软件，用于分析成人头颈部 CTA 图像，标记疑似大血管闭塞（LVO）和中血管闭塞（MeVO）病例。该设备以人工智能深度学习算法并行于标准诊疗流程运行，向用户发送通知和压缩预览图像，但不改变原始图像，也不作为诊断设备使用。

## 预期用途
用于分析 18 岁及以上成人或过渡期青少年的头颈部 CTA 图像，通过标记和沟通疑似阳性发现，协助医院网络和受过适当培训的医学专家进行工作流程分诊。

## 技术说明
采用人工智能深度学习算法分析图像，与标准诊疗图像解读并行运行，向用户呈现疑似发现病例的通知；通知包含仅用于信息目的的压缩预览图像，不改变原始医学图像。

## 关键参数
- 敏感性：81.4 %（主要终点，95% CI 为 71.6-89%。）
- 特异性：85.5 %（主要终点，95% CI 为 78-91.2%。）
- 阴性预测值：97.6 %（次要终点，95% CI 为 96.4%-98.5%。）
- 阳性预测值：38.4 %（次要终点，95% CI 为 28.7%-49.1%。）
- 阳性似然比：5.6（次要终点，95% CI 为 3.6-8.7。）
- 阴性似然比：0.22（次要终点，95% CI 为 0.14-0.34。）
- 通知时间：1.09 minutes（标记扫描详情输入 Aidoc 工作列表的时间，对比 predicate 为 2.23 分钟。）

## 组成部分
- 算法模块：用于图像处理。

## 原始依据
- [K261317 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k261317.pdf)（C）
- [openFDA 510(k) K261317 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K261317%22&limit=1)（C）
- [openFDA UDI 查询 BriefCase-Triage](https://api.fda.gov/device/udi.json?search=BriefCase-Triage)（C）
- [openFDA 召回查询层（K261317）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K261317%22&limit=5)（C）
- [openFDA MAUDE查询层（K261317）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K261317%22&limit=3)（C）

## 未知与边界
- 文本未提供具体训练数据集规模、图像数量或算法版本信息。
- 文本未提供完整临床研究样本量、研究地点数量或患者人口学细节。
- 文本未提供设备的具体硬件要求、部署环境或软件版本号。
- 文本未提供除敏感性、特异性、PPV、NPV、PLR、NLR 和通知时间之外的其他性能指标。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
