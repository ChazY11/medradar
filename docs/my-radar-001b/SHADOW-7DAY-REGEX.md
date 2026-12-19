# MY-RADAR-001B · 跨 7 天真实样本影子对比与正则修复（2026-12-13~19）

- 样本：只读拉取生产 `/srv/medradar/data/radar/daily/2026-12-13..19.json`，共 **326 条**；001A main 影子包 vs 001B 当前 main。
- 初始主类型差异 **101（31.0%）**；修复后 **97（29.8%）**。

## 本轮修复（明确 001B 误标）
1. **FINANCE_RE 词边界**：旧 `ipo` 无边界，匹配到 `Bipolar` 中的 `ipo`，使试验标题「Comparing tVNS to rTMS and tDCS for Patients With Bipolar Depression」被标 financing。改为 `\bIPO\b`、`\bseries\s+[a-e]\b`、`\braises\b` 等；trial 不再误带 financing/investment。（试验主类型仍是 started vs 001A status_change 的设计差异）
2. **SAFETY_RE 补充语境**：旧规则不识别 MHRA「Do not use heated or frozen tummy belts for baby colic: risk of serious burns」；新增 `警告勿用` / `do not use[^\n]{0,120}\brisk\b` / `stop using affected`（对齐 001A）。该条从 regulatory_change_other 变为 safety_alert；7 天内消除 4 条 safety_alert 差异。
3. **ADVERSE_RE 去裸词**：旧 `injury|death` 使「A Study Of Oral Baclofen In Humans With Spinal Cord Injury」被标 adverse_event_signal；改为要求报告语境：`adverse event report`、`injury report`、`death report`、`MAUDE`、`MDR`、`malfunction`、不良事件/死亡事件/死亡病例/伤害事件/故障。保留既有设计：试验标题含「paused after adverse event」仍以 clinical_trial_status_change 为主（既有回归测试）。

## 修复后 7 天差异分布（97 条）
- clinical_trial_status_change -> clinical_trial_started ×69（001B 按 #1546 试验注册默认 started；001A registry 默认 status_change，设计分歧）
- product_recall -> safety_alert ×5（001A 将 URL slug `/medical-device-recalls-and-early-alerts/` 纳入文本误报 recall；001B 保持 safety_alert）
- organization_people_change -> other ×4（001A 用 CEO/CFO 子串误报，001B 正确）
- other -> financial_report ×4（纯 8-K/重大协议类 001B fallback，语义合理）
- paper_publication -> other ×3（kind=clinical 泛化覆盖研究项目，待后续评估）
- regulatory_change_other -> regulatory_clearance_other ×3（Grail FDA approval 等，001A 正则缺陷）
- financing -> acquisition ×3（Medtronic invests in M&A 语义分歧）
- financing -> investment ×2、financial_report -> organization_people_change ×2（001B 更细）
- 其余 ×1：financial_report -> regulatory_change_other、new_product_launch -> financial_report

## 验证
- `tests/test_my_radar.py` **35 passed**（新增 FINANCE 词边界、MHRA do-not-use、Spinal Cord Injury 三组回归；保留 paused trial 既有测试）。
- 7 天影子对比脚本：`latest/shadow_multi_a.py` / `shadow_multi_b.py`；差异 101→97，Baclofen 无 adverse 标签、tVNS 无 financing、MHRA 主类型 safety_alert。
- 样本来自生产只读 SSH 拉取，未改生产数据；不改筛选口径/偏好 schema/UI；生产部署待 ROLE03。
