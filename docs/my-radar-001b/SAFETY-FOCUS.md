# MY-RADAR-001B · 安全提醒展开/定位焦点修复

- 背景：安全提醒 `#mr-security` 区域在每次 renderAll 重建 innerHTML：
  1. 点击「展开查看/收起」(`data-mr-safety-toggle`) 后原按钮被替换，焦点落到 body；
  2. 点击「在日报中定位」(`data-mr-safety-locate`) 后原按钮消失、目标行滚动/高亮，但焦点未转移（落到 body）。
- 改进：
  - 展开/收起：`renderAll()` 后在新渲染的 `#mr-safety` 中查找 `[data-mr-safety-toggle]` 并 focus（aria-expanded 随新 DOM 正确更新）；
  - 定位：`renderAll()` + 目标行 `scrollIntoView`/高亮后，查找目标行内首个可聚焦控件（`a[href],button:not([disabled]),input:not([disabled]),select:not([disabled])`）并 focus；
  - 不改安全提醒折叠状态、定位高亮计时或筛选逻辑。
- 验证：
  - `tests/test_my_radar.py` **83 passed**（新增 `test_safety_toggle_and_locate_focus`）。
  - Chrome CDP 安全提醒焦点专项 **3/3 通过**：
    - 安全提醒存在；focus 展开按钮并点击 → 新 toggle 为 activeElement、aria-expanded=true、列表可见、非 body；
    - focus 第一个「在日报中定位」并点击 → 目标行 `li[data-mr-index=3]` 存在且可见、activeElement 为行内 A 链接（row.contains(activeElement)=true）、非 body、mode=all、无溢出。
  - 回归：每日 29/29、safety 5/5、safety ARIA 3/3 通过。
  - 生产部署待 ROLE03。
