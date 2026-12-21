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
