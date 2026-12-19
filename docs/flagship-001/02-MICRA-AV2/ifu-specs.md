# Micra AV2 · IFU、适应证与物理规格状态（2026-12-19）

## 1. 官方参考手册/IFU 获取状态
- 官方 Reference Manual PDF（M019280C001B_view.pdf）与印度规格表：服务器请求返回 200 但仅 1105 字节的 Medtronic 访问拒绝页面；web_fetch 返回 HTTP 403 Access Denied。
- 因此本轮 **没有取得完整 IFU 原文**；下列适应证和规格来自 Medtronic 官方产品页/官方 PDF 的公开搜索片段，证据等级 **C**，需人工打开原文复核并记录页码。

## 2. 适应证（官方页面片段，部分句子被截断）
- Micra AV2 Model MC2AVR1 is indicated for VDD pacing in patients when a dual chamber transvenous pacing system is considered a poor option or not deemed necessary for effective therapy, and when a right ventricular transcatheter pacing system promoting AV synchrony at rest is acceptable. Conditions w...
- 完整适应证条件句、禁忌证与警告未取得，列为待办；不得根据片段补齐未显示的禁忌证。

## 3. 物理/电池规格（Medtronic 官方产品页订购信息片段）
| 参数 | 数值 | 单位 |
|---|---|---|
| 体积 | 0.8 | mL |
| 质量 | 1.75 | g |
| 长度 | 25.9 | mm |
| 外径 | 6.7 / 20.1 | mm / Fr |
| 电池 | Lithium-hybrid CFx silver vanadium oxide | — |

## 4. MRI
- 官方规格表搜索片段：SureScan technology approved for **≤3T, including low-field MRI**。
- 完整 MRI conditions（场强、序列、SAR 等）需从 Reference Manual / SureScan technical manual 获取；当前仅记录片段（C级），不能替代临床 MRI 条件。

## 5. 厂商寿命声明（不是独立临床结果）
- 官方页面搜索片段：Micra AV2/VR2 projected median longevity nearly 16–17 years；>80% patients only need one Micra device for life。
- 这是厂商宣传/模型声明（C级），依赖起搏比例/振幅/阻抗等条件；不能写成 AV2 专属临床随访结果。

## 6. 下一步
1. 人工浏览器打开 Medtronic 官方 Reference Manual（M019280C001B）与规格表，保存原文段落与页码；
2. 补全适应证、禁忌证、MRI conditions、算法/感知参数；
3. 将 C 级片段升级为 A 级原文后，再更新结构化 JSON。