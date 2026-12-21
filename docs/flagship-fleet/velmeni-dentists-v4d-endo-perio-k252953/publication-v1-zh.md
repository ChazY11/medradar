# Velmeni for Dentists (V4D)  Endo-Perio — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
Velmeni for Dentists (V4D) Endo-Perio 是一款并发读取的计算机辅助检测软件，用于辅助牙医在数字咬翼片、根尖片和全景片上检测牙齿解剖结构、颌骨解剖结构、骨水平和根管治疗牙。该器械为牙医检查患者牙齿X线片提供额外信息，不替代牙医的完整检查或临床判断。

## 预期用途
辅助牙医在数字咬翼片、根尖片和全景片上临床检测牙齿解剖结构（牙釉质、牙冠牙本质、牙髓和牙根）、颌骨解剖结构（颏孔、下牙槽管和上颌窦）、骨水平（釉牙骨质界和牙槽嵴骨）以及根管治疗牙（RCT），适用于15岁及以上患者的恒牙。

## 技术说明
该软件为并发读取的计算机辅助检测软件，通过 Backend API、Queue、AI-Worker 和 ML Engine 处理灰度X线片（支持 jpeg 和 png 扩展名）并返回分析结果；用户可编辑模型输出的分割结果和骨水平标志点。

## 关键参数
- 适用年龄下限：15 years（适应证限定为15岁及以上患者的恒牙。）
- 下颌管敏感性：99.8 %（全景片下颌管主要终点敏感性分析。）
- 颏孔敏感性：81.5 %（全景片颏孔主要终点敏感性分析。）
- 上颌窦敏感性：99.8 %（全景片上颌窦主要终点敏感性分析。）
- 颏孔假阳性率：0.18（颏孔 FPR 共同主要终点估计值。）

## 组成部分
- Queue：接收并存储来自 Backend API 的消息，以发送给 AI-Worker。
- AI-Worker：通过 Queue 接受 Backend API 的X线片分析请求，将灰度X线片传递给 ML Engine，并返回分析结果。
- Database and File Storage：存储用户数据、患者档案、分析结果、X线片及相关数据。
- VELMENI BRIDGE (VB)：作为 Backend API 与第三方软件（如患者管理或影像软件）之间数据交换的通道。
- Rejection Review (RR) module：捕获牙科专业人员拒绝的 ML 检测结果，用于未来产品开发及上市后监测评估。

## 原始依据
- [K252953 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf25/k252953.pdf)（C）
- [openFDA 510(k) K252953 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K252953%22&limit=1)（C）
- [openFDA UDI 查询 Velmeni for Dentists (V4D)  Endo-Perio](https://api.fda.gov/device/udi.json?search=Velmeni+for+Dentists+(V4D)++Endo-Perio)（C）
- [openFDA 召回查询层（K252953）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K252953%22&limit=5)（C）
- [openFDA MAUDE查询层（K252953）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K252953%22&limit=3)（C）

## 未知与边界
- 文本未提供临床研究数据。
- 文本未列出具体软件版本号或算法细节。
- 文本未提供完整的性能指标表（如所有解剖结构的敏感性、特异性、FPR 等）。
- 文本未说明处方使用或非处方使用的最终选择。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
