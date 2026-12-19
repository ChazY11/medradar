# MY-RADAR-001B · 无障碍补充：安全提醒展开状态 + 摘要区域语义

- 平台安全提醒：展开/收起按钮增加 `aria-expanded`（false/true 与实际状态同步）与 `aria-controls="mr-safety-list"`；展开后的列表 `<ul class="mr-safety-list" id="mr-safety-list">` 对应。
- 已保存关注摘要：`#mr-saved-summary` 增加 `role="region" aria-label="已保存关注摘要"`，便于读屏识别区域。
- 无行为/样式/数据变化，仅补语义。
- 验证：
  - `tests/test_my_radar.py` **54 passed**（新增 `test_safety_toggle_and_summary_aria`）。
  - Chrome CDP ARIA 专项 **3/3 通过**：
    - 初始：摘要 role=region、aria-label=已保存关注摘要；安全按钮 aria-expanded=false、aria-controls=mr-safety-list；
    - 展开：aria-expanded=true；`#mr-safety-list` 存在且 14 个 li；无横向溢出；
    - 收起：aria-expanded=false。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
