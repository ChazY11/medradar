# MY-RADAR-001B · 设置/引导重渲染时保持键盘焦点

- 背景（可访问性）：设置面板/首次引导中，勾选复选框、输入搜索、切换步骤等都会调用 `renderPanel()` 重建 body/foot；此前被聚焦的控件被移除后焦点丢到 body，键盘用户无法连续勾选或 Tab 接续。
- 改进：
  - `renderPanel()` 开头调用 `_capturePanelFocus()`：仅当 activeElement 位于 `#mr-panel-body/#mr-panel-foot` 时捕获：
    - 有 id → 记录 id；
    - 有 data 属性（data-dom、data-tech、data-tech-a-id、data-co、data-recent-co、data-template、data-kw-remove、data-product-remove、data-co-remove、data-sector、data-event-rule、data-clear、data-product、data-family、data-sec-nav、data-summary-sec 等）→ 记录 tag + 属性名/值；
    - 无标识（如下一步/上一步按钮）→ 记录 fallback。
  - `bindPanelBody()` 末尾（含引导分支提前返回前）调用 `_restorePanelFocus()`：按 id 或属性值恢复同一控件焦点；只有 fallback 时聚焦新面板首个可用控件（body 首个非隐藏 input/select/textarea/button，或 footer 首个按钮）。
  - 初始 `openPanel()` 时 activeElement 在面板外，不捕获；原有关闭按钮聚焦逻辑不变。
- 验证：
  - `tests/test_my_radar.py` **58 passed**（新增 `test_panel_focus_restored_after_render`）。
  - Chrome CDP 焦点专项 **3/3 通过**：
    - 设置面板勾选 `input[data-dom=patient_monitoring]` 后重渲染：activeElement 仍是同一复选框、checked=true；
    - 技术搜索框 `#mr-tech-q` 输入「心电」触发重渲染后：activeElement 仍是 `#mr-tech-q` 且 value=心电；
    - 首次引导第 1 步聚焦并点击「下一步」：进入第 2/4 步，activeElement 为第 2 步首个模板按钮「平台默认」，位于面板内。
  - 回归：每日 29/29、标签键盘 3/3、无障碍 4/4、导出导入 4/4、偏好上限 2/2 全部通过。
  - 生产部署待 ROLE03。
