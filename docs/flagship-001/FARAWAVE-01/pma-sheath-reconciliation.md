# FARAWAVE · PMA 编号与鞘口径核实（2026-12-19）

## 1. PMA 编号冲突解决
- openFDA 登记：**P230030**。
- FDA 审批函 `P230030A.pdf`（页面顶部 Re: **P230030**，日期 **January 30, 2024**）：批准 Boston Scientific Corporation 的 FARAPULSE Pulsed Field Ablation System（含 FARAWAVE Pulsed Field Ablation Catheter 等），Product Code **QZI**。→ 确认 PMA 编号为 **P230030**。
- SSED 文件 `P230030B.pdf` 页脚反复显示 “PMA P240030” — 与审批函/openFDA 不一致；判断为 SSED 制作/页脚编号错误（P240030 审批函 URL 返回 404）。
- 结论：采用 **P230030**，并在引用 SSED 时保留页脚编号异常说明；不因页脚错误改变 PMA 身份。

## 2. 12F vs 13.1 Fr 鞘口径
- IFU `P230030C.pdf` 明确：FARAWAVE Catheter 是 **12F** catheter（页面标注 **12F (4mm)**）；兼容 FARADRIVE Steerable Sheath；有 31 mm 和 35 mm 两种尺寸。
- SSED Bench Table 1 的 Use Conditions Test 验收标准写的是：“Device fits in a **13.1 Fr** sheath” — 与 IFU 的 12F 标称不同。
- 解释（待厂商/原始测试报告确认）：13.1 Fr 可能是测试用工装/鞘的内径或带公差验收边界；12F 是导管标称外径。两条记录分别来自 IFU 与 SSED bench 验收标准，**不应互相改写**。
- 本档同时保留：标称 **12F**；bench use-condition 验收 **13.1 Fr sheath**。

## 3. 新增来源
- P230030A 审批函（FDA，2024-01-30，P230030，QZI）。
- P230030C IFU（4.1 MB，文本 374,057 chars；12F (4mm)、31/35mm、FARADRIVE 兼容）。