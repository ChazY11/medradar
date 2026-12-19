# MY-RADAR-001B · 纯 8-K（kind=regulatory）无监管信号 → financial_report

- 背景（第 29 轮影子审计，2026-12-13~19，001A vs 001B）：共 326 条样本，97 条差异；其中 `financial_report → regulatory_change_other` 1 条：BIOMERICA INC 8-K EX-10.1（kind=regulatory，source SEC EDGAR 8-K），001A 为 financial_report，001B 为 regulatory_change_other。
- 根因：`classify_event` 中 `kind=='regulatory'` 先添加占位 `regulatory_change_other`，然后 8-K fallback 条件 `set(tags) <= {'other'}` 不成立，未追加 financial_report；该条实际没有具体监管信号（无 REG_CHANGE_RE、无 approval/510(k)/PMA/De Novo 等）。
- 修复：
  - 在加入 kind base 前记录真实信号标签 `_pre_reg_tags = set(tags)`；
  - 若文本含 8-K 且 `financial_report` 未命中、且真实信号仅 `other`/空（`not (_pre_reg_tags - {'other'})`），追加 `financial_report`；
  - 若此时仅剩占位 `regulatory_change_other` 且 `_reg_change` 为 False（无真实变更信号），移除该占位；
  - 有真实监管信号（如 REG_CHANGE_RE、FDA approval/510(k)/PMA/De Novo/tag approval等）时保持原判定，不覆盖。
- 验证：
  - `tests/test_my_radar.py` **48 passed**：新增 `test_8k_regulatory_kind_without_signal_is_financial_report`（BIOMERICA 样例 → financial_report 且无 regulatory_change_other；含 FDA approval 的 8-K 仍 regulatory_clearance_other 且无 financial_report）。
  - 7 天真实样本影子对比重跑：差异 **97 → 96**；BIOMERICA：001A financial_report、001B financial_report、tags=['financial_report']。
  - 每日情报 Chrome 回归 **29/29 通过**（本地重建后）。
  - 生产部署待 ROLE03。
