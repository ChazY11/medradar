# MY-RADAR-001B · 修复 001A 雷达发现「减少此类推荐」无效

- 背景：雷达发现接入 001A 技术（#1671）后，若用户仅关注 001A 技术（无 domains/technologies/keywords），发现条目因 001A 技术命中；点击「减少此类推荐」时 reduce 的 targets 只从已选 domains / 子技术收集，为空后回退去 mute 条目的第一个 domain id；但 001A 发现基集不读取 muted domains，导致 toast 声称已减少、条目仍在，属于真实缺陷。
- 修复（无 schema 变化，复用 `discovery_muted_domains` 通用 muted ID 列表，容纳 001A 技术 ID）：
  - 新增 `activeSavedTechA()`：`selected_technologies_001a` 过滤掉 muted IDs；
  - `hasDiscovery()` 用 `activeSavedTechA().length`：mute 掉唯一 001A 技术后发现入口正确收敛（无发现种子时切回 all）；
  - 发现基集匹配 `matchesBase` 的 001A 使用 `activeSavedTechA()`；
  - 发现 relevance 排序的 001A 得分与原因文本过滤 muted 001A；
  - `reduce` targets 追加 `item.technology_ids_001a` 中属于已选 001A 技术的 ID；撤销/设置恢复沿用现有 `discovery_muted_domains` 机制。
  - 说明：muted 列表仍受既有上限与 sanitize 约束；关键词-only 场景保持原提示口径。
- 验证：
  - `tests/test_my_radar.py` **67 passed**（新增 `test_discovery_reduce_supports_001a_tech`；同步更新 `test_discovery_integrates_001a_technologies` 的 activeSavedTechA 断言）。
  - Chrome CDP 001A 发现减少/撤销专项 **5/5 通过**：
    - 预置仅 `selected_technologies_001a=['clinical_validation']`、default_view my；发现 tab 可见、mode my；
    - 发现视图 1 条且含「减少」按钮；点击后：`discovery_muted_domains=['clinical_validation']`、发现 tab 隐藏、`aria-selected` mode=all、toast「已减少此类推荐，可在设置中恢复」含撤销按钮；
    - 点击撤销：muted=[]、发现 tab 恢复可见；再进发现 1 条可显示、无溢出。
  - 既有回归：`discovery_001a_test` 2/2、`discovery_test` 7/7、每日主流程 29/29 通过。
  - 生产部署待 ROLE03。
