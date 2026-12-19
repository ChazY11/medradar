# MY-RADAR-001B · 仅看收藏（收藏回看入口）

- 背景：卡片已有「收藏」并持久化到 `prefs.bookmarks`，但此前没有回看入口，收藏后无法集中查看。
- 新增临时筛选 `temp.onlyBookmarked`（不写入长期偏好）：
  - 快捷筛选栏新增按钮「仅看收藏（N）」（N 为当前已收藏条目数，随收藏变化实时更新；`aria-pressed` 表示开启状态）。
  - 开启后只显示当前页中 id 在 `prefs.bookmarks` 的条目；与其他维度/搜索/分时条件继续 AND。
  - 激活时显示可移除 chip「仅看收藏」；关闭后恢复原有结果；tempCount/清除本次筛选包含该状态。
  - 收藏/取消收藏 action 改为调用 `renderAll()`：在仅看收藏视图中取消收藏会立即移除该条并展示空状态；取消后快捷按钮计数同步更新。
  - 刷新后 `bookmarks` 持久化，重新开启仅看收藏仍能看到；不改 schema_version、不新增长期偏好字段。
- 验证：
  - `tests/test_my_radar.py` **43 passed**（新增 onlyBookmarked/quick/count/chip/matches token 断言）。
  - Chrome CDP 收藏专项 **5/5 通过**：
    - 收藏首条 → prefs.bookmarks 含 id，按钮文本「仅看收藏（1）」，toast 已收藏本条；
    - 点击仅看收藏 → rows=1 且正是该书签条目，chip「仅看收藏」，aria-pressed=true，无溢出；
    - 在仅看收藏中取消收藏 → rows=0，bookmarks=[]，空状态可见；
    - 关闭仅看收藏 → 恢复 50 条，按钮「仅看收藏（0）」；
    - 再次收藏并刷新页面 → 开启仅看收藏 rows=1（持久化）。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
