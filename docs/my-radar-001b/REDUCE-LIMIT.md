# MY-RADAR-001B · 卡片「减少此类推荐」遵守 discovery_muted_domains 上限（50）

- 背景：`MR_LIMITS.discovery_muted_domains=50` 且 loadPrefs/sanitize 会截断，但卡片 reduce handler 直接 `prefs.discovery_muted_domains=uniq(oldM.concat(targets))`，在会话内可超过 50 且无提示（刷新后才被截断）。与刚修复的卡片企业/技术上限同类。
- 改进：
  - 计算 `_merged=uniq(oldM.concat(targets))` 与 `_wasNew`（targets 是否有不在 oldM 的新 id）；
  - 若 `oldM.length >= MR_LIMITS.discovery_muted_domains` 且 `_wasNew` → `toast('被减少的推荐已达上限 50 个，请在设置中恢复')` 并 return（不改 prefs、不 renderAll、不提供撤销）；
  - 否则写入 `_merged.slice(0, MR_LIMITS.discovery_muted_domains)`；既有减少成功/撤销逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **105 passed**（新增 `test_reduce_muted_domains_limit`）。
  - Chrome CDP 减少上限专项 **2/2 通过**：预置 001A clinical_validation（发现 1 行可用）+ 50 个 dummy muted，显式点发现 tab；focus 首行 reduce 点击 → toast「被减少的推荐已达上限 50 个，请在设置中恢复」、无撤销按钮、localStorage muted 数仍 50、mode 仍 discovery、焦点仍在 reduce 按钮。
  - 回归：每日 29/29、发现 001A reduce 5/5、关键词 reduce 2/2 通过。
  - 生产部署待 ROLE03。
