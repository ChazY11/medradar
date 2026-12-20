# MY-RADAR-001B · 活跃筛选条与摘要 opener 保存后焦点修复

- 背景（renderAll 重建导致的两处焦点丢失）：
  1. `#mr-active` 活跃筛选条每次 renderAll 重建 innerHTML；点击临时筛选 chip 的 × 或「清除本次筛选」后按钮被移除，focus 落到 body；
  2. 从「已保存关注」摘要维度按钮（`#mr-saved-summary` 内按钮）打开设置并点「保存设置」：closePanel 先聚焦旧摘要按钮，随后 renderAll 重建摘要 innerHTML，焦点丢失。
- 改进：
  - `renderAll` 捕获焦点时同时记录 `_afocus = activeElement.closest('#mr-active')`；重排/更新末尾，若原焦点在活跃筛选条则聚焦当前选中 `#mr-tabs` tab（与卡片操作/隐藏行回退逻辑并列）；
  - 设置保存处理器：`closePanel(); renderAll();` 后若 `document.activeElement===document.body`，则聚焦选中 tab（仅 opener 被重建时生效；opener 仍存在如 `#mr-open` 时保持原焦点）；
  - 卡片操作焦点保持、toast/onboarding/safety 等既有逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **84 passed**（新增 `test_active_chip_and_summary_opener_focus`；同步更新旧 renderAll focus 单测 token）。
  - Chrome CDP 专项 **5/5 通过**：
    - 应用「仅看新增」临时筛选后活跃条含「移除 仅看新增」+「清除本次筛选」；focus 移除按钮点击 → chip 清空、焦点=选中 tab、非 body、无溢出；
    - 再次应用后 focus「清除本次筛选」并点击 → 活跃条清空、焦点=选中 tab、非 body；
    - 预置选中关键词 medical（My 模式），focus 摘要「关键词…」按钮点击 → 打开设置；点击「保存设置」→ 面板隐藏、摘要重建后焦点=选中 tab（My）、非 body。
  - 每日主流程 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
