# MY-RADAR-001B · 001A↔001B 真实样本事件分类影子对比（2026-12-19）

- 样本：2026-12-19 生产日报 JSON 全量 51 条；001A 使用 main 0be50cb0 影子包（daily_adapter → classify_event），001B 使用同 main 的 `my_radar.classify_event`。
- 初始主类型差异：**22 / 51**。本轮修复后：**20 / 51**。

## 本轮修复（明确 bug）
- `HugeMed 获 510(k) 清关：Single use Stent Removal Cystoscope...` 被 001B 误标为 `product_recall`：旧 `RECALL_RE` 裸匹配 `removal/removes`，命中器械名中的 Stent Removal；001A 为 `fda_510k_clearance`。
- 现 `RECALL_RE` 对齐 001A 召回语境：`recalls?/recalled/recalling`、召回、Field Safety Notice/FSN、early alert（含 removes/recall）、`removes…devices?/products?/catheters?/bloodlines?/systems?/models?/software/monitors?/pumps?`、撤除/停用/撤市；移除裸 removal/removes。
- 结果：HugeMed 变为 `fda_510k_clearance` 且无 `product_recall` 标签；B.Braun “Removes Low Volume Bloodlines” 仍为 `product_recall`；FDA 早期警示更正/说明更新为 `safety_alert`（不含 product_recall）。

## 剩余 20 条差异（暂不盲从 001A，记录待后续评估）
- `clinical_trial_status_change -> clinical_trial_started` × 10：001B 按既有决定（#1546）把试验注册默认归为 started；001A 对无启动/结果词且 registry/kind=trial 的默认给 status_change。属口径分歧，先保持 001B 现状。
- `product_recall -> safety_alert` × 2：FDA 早期警示 Issues Correction / Updates Use Instructions；001B 标安全警告，001A 标召回。
- `guideline_update -> other` × 1：ADA 指南文章 kind=clinical，001B 的 clinical 泛化抢占逻辑把 guideline 降为 other（001B 内部排序也把 paper_publication 排在 guideline 前），待后续修 clinical 覆盖逻辑。
- `other -> financial_report` × 1：春立医疗中期股息，001B 识别为财报，001A 未识别；001B 更合理。
- `regulatory_change_other -> regulatory_clearance_other` × 1：Grail FDA approval；001A 因 FDA approval 正则转义问题落到 kind=approval fallback（change_other），001B 归 clearance_other 更合理，待 001A 修。
- `financial_report -> financing` × 1：Valion Bio 8-K，001B 扫描了分析文字中的“融资”推测词导致主类型 financing；待收紧事件分类文本范围（analysis/unknown 不参与事实分类）。
- 其余 5 条为融资/投资/并购/制造/合作优先顺序差异（001A 与 001B 的 regex/CANON_ORDER 不同）。

## 验证
- `tests/test_my_radar.py` **27 passed**（新增 Stent Removal 510(k)、FDA 召回、B.Braun Removes Bloodlines、Outset Early Alert 回归）。
- 影子对比脚本：`latest/shadow_run_a.py`（001A 影子包）与 `shadow_run_b.py`（001B stub 加载），差异 22→20。
- 未改变筛选口径、偏好 schema 或前端；不影响计数。
- 生产部署待 ROLE03。
