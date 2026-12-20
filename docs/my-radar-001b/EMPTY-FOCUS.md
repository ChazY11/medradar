# MY-RADAR-001B · 空状态按钮焦点恢复

- 背景：`emptyBlock` 生成的按钮点击后焦点丢失到 body：
  1. 「查看最近7天」：展开日期后 `recent.disabled=true` 禁用了当前聚焦按钮，浏览器把焦点移走；
  2. 「查看全部情报」（zero/bookmark_other 与通用空状态两处）：`renderAll()` 后空状态隐藏或重建，原按钮被移除；
  3. 「浏览雷达发现」：`ui.mode='discovery';renderAll();` 后空状态重建，原按钮被移除。
- 改进：
  - 最近7天：展开日期并禁用按钮后，若日期列表存在 `a`，focus 首个日期链接；
  - 查看全部情报（两处）与浏览雷达发现：`renderAll()` 后 focus 当前选中 `#mr-tabs` tab（try/catch 兜底）；
  - 不改空状态文案、按钮动作与筛选逻辑。
- 验证：
  - `tests/test_my_radar.py` **89 passed**（新增 `test_empty_state_buttons_restore_focus`）。
  - Chrome CDP 空状态焦点专项 **4/4 通过**：
    - 预置关键词 zzzz-nosuch-keyword + 001A clinical_validation（My 模式零结果）：zero 空状态出现且含「查看最近7天」；
    - focus 最近7天并点击：展开 7 个日期链接、activeElement=首个日期链接、非 body、按钮 disabled=true；
    - focus 查看全部情报并点击：mode=all、可见行 50、empty 隐藏、activeElement=选中 all tab、非 body、无溢出；
    - 重新加载零结果 My 后 focus 浏览雷达发现并点击：mode=discovery、activeElement=选中 discovery tab、非 body、无溢出。
  - 回归：每日 29/29 通过。
  - 生产部署待 ROLE03。
