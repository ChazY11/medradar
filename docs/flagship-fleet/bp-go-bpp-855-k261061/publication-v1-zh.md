# BP Go (BPP-855) — 医疗器械技术档案

> 质量状态：verified · Founder 2026-12-22 批量批准；自动质检 draft_passed；证据等级 C；非独立临床复核

## 摘要
BP Go 是 Wellvii Inc. 的非侵入式血压点测设备，采用示波法从手指根部测量血压与脉率。该设备通过 510(k) K261061 获实质等同性认定，与已上市 predicate 设备 MDMouse（K081924）比较。

## 预期用途
用于从左手食指根部进行非侵入式血压（NIBP）和脉率的点测并记录结果；仅适用于 18 岁及以上、左手食指周长 5.1 cm 至 8.0 cm 的人群。

## 技术说明
采用示波法：用户将手指插入袖带并收紧绑带，袖带充气至 230 mmHg 后放气至 30 mmHg，通过检测袖带压力中的小搏动幅度变化计算收缩压和舒张压；脉率由示波信号的峰峰值计算。

## 关键参数
- 袖带充气压力：230 mmHg（袖带充气至该压力。）
- 袖带放气压力：30 mmHg（袖带放气至该压力。）
- 适用手指周长下限：5.1 cm（左手食指周长适用范围下限。）
- 适用手指周长上限：8.0 cm（左手食指周长适用范围上限。）
- 脉率测量范围：40-140 bpm（BP Go 的脉率测量范围。）
- 脉率准确度：± 1.23 bpm（在 51 至 102 bpm 范围内的准确度。）
- 临床验证脉率范围：51 to 102 bpm（临床验证覆盖的脉率范围。）
- 脉率 ARMS：1.23 bpm（在 51 至 102 bpm 测试范围内的脉率准确度 ARMS。）

## 组成部分
- 手指袖带：用户将手指插入并收紧绑带以固定手指的袖带。

## 原始依据
- [K261061 510(k) Summary (FDA public PDF)](https://www.accessdata.fda.gov/cdrh_docs/pdf26/k261061.pdf)（C）
- [openFDA 510(k) K261061 监管记录](https://api.fda.gov/device/510k.json?search=k_number:%22K261061%22&limit=1)（C）
- [openFDA UDI 查询 BP Go (BPP-855)](https://api.fda.gov/device/udi.json?search=BP+Go+(BPP-855))（C）
- [openFDA 召回查询层（K261061）](https://api.fda.gov/device/recall.json?search=k_numbers%3A%22K261061%22&limit=5)（C）
- [openFDA MAUDE查询层（K261061）](https://api.fda.gov/device/event.json?search=device.k_number%3A%22K261061%22&limit=3)（C）

## 未知与边界
- 未提供设备的具体组件清单、尺寸、重量或电池信息。
- 未提供血压测量范围及血压准确度的完整规格表。
- 未提供软件版本、网络安全或数据存储/传输相关信息。
- 未提供临床研究中血压测量范围的具体数值。
- 未进行独立临床/工程复核；本案为公开 510(k) Summary 自动抽取 + Founder 批量人工批准（C 级证据）
