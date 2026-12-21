# P1 新目标研究卡：Medtronic PulseSelect PFA System（2026-12-22）

## 身份（openFDA 核实）
- 申请人：Medtronic, Inc.
- PMA：P230017；openFDA 查询共 13 条（含补充）；原始记录 decision_date 2023-12-13；最新可见补充 S013 2026-11-30。
- UDI（brand_name:PulseSelect）共 8 条记录，涵盖发生器/导管/配件：PSCC100（导管，UDI-DI 00763000617554）、PSG100、PSRC100、PSRC101、PSCIC101、PSEGM100、PSFS100 等。
- 目标导管型号：PSCC100（需在后续与官方IFU/规格表确认对应关系）。

## 原始来源尝试与限制
- openFDA PMA JSON：P230017（13条）与 UDI JSON（brand_name:PulseSelect，8条）可访问并作为身份依据。
- FDA P230017B PDF 本地无代理下载返回 404，未取得可核验 SSED 页级原文。
- Medtronic 加拿大官方规格 PDF 下载返回 1103 字节 HTML（反爬/非PDF），未取得可用规格表。
- 本次不填写电极数/环路直径/轴径/长度/临床结果等参数，待获取官方产品页/IFU/SSED 后按页核实。

## 下一步验证门
1. 通过可见Chrome或无代理合法访问 Medtronic 产品页/规格PDF/IFU，保存型号、页码/摘录；
2. 查 P230017 SSED/IFU 取得适应证、临床终点与安全性数据；
3. 将 PSCC100 与发生器/配件型号边界分开，不把配件或其他 PFA 产品参数归到目标导管；
4. 完成后升级为 A/B 级标准产品档案，未核实项保持 unverified。


## 2026-12-22 官方产品页补充（Chrome/CDP 读取）
- 型号/订货：PSCC100 = PulseSelect PFA catheter；PSG100 = PulseSelect PFA generator。
- 导管：9 电极（sense/ablate/pace）、25 mm 环路、9 Fr over-the-wire 双向可调弯轴、固定电极间距、20° 前倾。
- 接触反馈：发生器显示实时组织接触；阻抗型 proximity indicator，单电极灵敏度、可配置阈值、自动基线阻抗、内置消融计数器。
- 发生器：自动过流检测、可选 R 波门控、膈神经测试脉冲。
- 兼容：FlexCath Contour 10 Fr 可调弯鞘；FlexCath Cross 经房间隔方案。
- 页面适应证：药物难治、复发性、症状性阵发性 AF 及持续性 AF（厂商页面 FAQ）。
- 页面临床摘要（C级厂商声明，不是独立复核）：PULSED AF 每队列主要安全事件率 0.7%；急性 PVI 1200/1200（100%）；全部 PV 在 <30 秒总能量应用内隔离。
- 限制：FDA P230017B PDF 本次404；官方规格PDF未成功解析；完整 IFU/禁忌/MRI 条件未提取；临床数据为厂商页面摘要，不能当作头对头或独立证据。
