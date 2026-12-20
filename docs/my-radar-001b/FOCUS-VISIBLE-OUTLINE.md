# MY-RADAR-001B · 键盘焦点可见样式（:focus-visible）

- 背景：CSS 仅有 `.mr-focus` 行高亮；没有统一 `:focus-visible` 规则，键盘用户在按钮/链接/输入/面板控件上的焦点提示依赖浏览器默认样式，可能不明显或与主题不一致。
- 改进（CSS 追加，不改任何 JS 行为）：
  - `.mr-root :focus-visible, .mr-overlay :focus-visible, .mr-toast :focus-visible { outline: 2px solid var(--accent,#0b5fd1); outline-offset: 2px; }`（My Radar 主区域、设置/引导面板、toast 内控件统一 2px accent 焦点轮廓）；
  - `@media (forced-colors: active)` 下使用 `outline: 2px solid Highlight` 适配 Windows 高对比模式；
  - 既有 `.mr-focus` 行定位高亮、reduced-motion 规则保持不变。
- 验证：
  - `tests/test_my_radar.py` **95 passed**（新增 `test_focus_visible_outline_styles`）。
  - Chrome CDP 焦点样式专项 **3/3 通过**：
    - 文档样式表可找到 `.mr-root :focus-visible` 规则且 outlineWidth=2px；
    - 从 `#mr-tabs` 的 all tab 开始真实 CDP Tab 按键 → 焦点落在 `#mr-open`，`matches(':focus-visible')=true`、outlineWidth=2px、outlineStyle=solid、outlineColor=rgb(11,95,209)、outlineOffset=2px；
    - 设置面板内 `#mr-panel-close` 计算样式 outlineWidth=2px、outlineStyle=solid（有统一轮廓）。
  - 回归：每日 29/29、a11y_audit 3/3、a11y 4/4 通过。
  - 生产部署待 ROLE03。
