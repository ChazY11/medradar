# MY-RADAR-001B · 生产许可证与 8-K 分类修复（影子对比 Round 2）

## 修复 1：医疗器械生产许可证 → manufacturing_change
- 问题（真实样本）：宜安科技公告「可降解镁骨内固定螺钉获得医疗器械**生产许可证**」；旧 `APPROVAL_RE` 把「生产许可证/生产许可」视为 approval，导致 primary `regulatory_clearance_other`；001A 为 `manufacturing_change`。
- 修复：从 `APPROVAL_RE` 移除「生产许可证/生产许可」；在 `MANUF_RE` 加入「生产许可证/生产许可」；若命中生产许可证且无注册变更措辞（`REG_CHANGE_RE` 不命中），将 `manufacturing_change` 提到 primary。普通「取得医疗器械注册证」仍 `regulatory_clearance_other`。
- 结果：宜安科技 primary `manufacturing_change`，无 `regulatory_clearance_other` 标签。

## 修复 2：纯 8-K 重大事项 → financial_report（仅 fallback）
- 问题（真实样本）：Valion Bio 提交 8-K（重大事项）；001A 为 financial_report，001B 为 other（FINANCIAL_RE 无 8-K）。
- 修复：仅在标题/摘要/来源命中 `8-K` 且现有标签仅为 `other`（即无更具体事件类型）时补 `financial_report`；不把 8-K 加入全局 FINANCIAL_RE，避免把 Microbot Medical 高管变动 8-K 升级成 financial_report。
- 结果：Valion primary financial_report；Microbot 高管变动保持 organization_people_change。

## 001A 侧问题记录（不盲从）
- 2 条 FDA 早期警示（Outset Correction / NxStage Updates Use Instructions）：001A 把 source_url 加入分类文本，URL slug `/medical-device-recalls-and-early-alerts/` 含 recalls 被误判 recall；001B 保持 `safety_alert`，更贴切。
- Grail FDA approval：001A 正则转义缺陷落到 kind=approval fallback（regulatory_change_other）；001B clearance_other 更准确。
- 春立医疗中期股息：001B financial_report，001A other；001B 更合理。

## 验证
- `tests/test_my_radar.py` **31 passed**（新增生产许可证、注册证保持 clearance、8-K Valion financial_report 回归；既有高管 8-K 不受影响）。
- 51 条真实样本影子对比：主类型差异 **17 → 15**。剩余：trial 默认口径 10、FDA 早期警示（001A URL 误报）2、Medtronic invests in M&A 1、Grail（001A 缺陷）1、春立股息 1。
- 不改筛选口径、偏好 schema、UI/计数；生产部署待 ROLE03。
