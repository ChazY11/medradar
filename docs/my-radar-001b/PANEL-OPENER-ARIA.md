# MY-RADAR-001B · 面板触发器 aria-haspopup / aria-controls / aria-expanded 同步

- 背景：设置/引导/临时筛选共用 `#mr-panel-overlay` 模态对话框（role=dialog aria-modal）；`#mr-open`、摘要按钮、quick 企业/技术/事件/产品按钮、`为什么与你有关` 原因按钮、空状态「调整关注范围」等多个 opener 都没有 `aria-haspopup="dialog"` / `aria-controls` / 打开状态 `aria-expanded`，读屏器无法得知按钮打开对话框及当前是否展开。
- 改进：
  - `openPanel()` 记录 opener 后（`document.activeElement` 或回退 `#mr-open`）：给 opener 设置 `aria-haspopup="dialog"`、`aria-controls="mr-panel-overlay"`、`aria-expanded="true"`；
  - `closePanel()`：将 opener `aria-expanded` 置 `false`（保留 haspopup/controls，表示该按钮仍会打开对话框）；
  - 既有 opener 焦点回归、overlay 点击关闭、Esc 分层逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **103 passed**（新增 `test_panel_opener_aria_expanded_state`）。
  - Chrome CDP 面板 opener 专项 **4/4 通过**：
    - focus `#mr-open` 点击打开设置：haspopup=dialog、controls=mr-panel-overlay、expanded=true、面板可见；
    - 点击关闭：expanded=false、面板隐藏、焦点回到 `#mr-open`；
    - focus `#mr-quick [data-quick=companies]` 打开临时筛选：haspopup=dialog、controls=mr-panel-overlay、expanded=true、标题含「临时筛选」；
    - 关闭：expanded=false、面板隐藏、焦点回到该 quick 按钮。
  - 回归：每日 29/29、focus 3/3、面板 Esc 6/6、引导收尾焦点 6/6 通过。
  - 生产部署待 ROLE03。
