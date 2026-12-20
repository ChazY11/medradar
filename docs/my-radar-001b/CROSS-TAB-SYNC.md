# MY-RADAR-001B · 同浏览器多标签页偏好同步（storage 事件）

- 背景：多个标签页同时打开日报/详情页时，在一个标签页里关注企业/收藏/修改设置，另一个已打开的「我的雷达」不会更新，需要手动刷新；偏好保存在 localStorage，浏览器会向同源其它标签页派发 `storage` 事件但此前未监听。
- 改进：初始化时增加 `window.addEventListener('storage', ...)`：
  - 仅当 `e.key===STORE` 且设置/引导/临时面板未打开（`!panel.open`）时处理，避免打断正在编辑的草稿；
  - 重新 `loadPrefs()`（含 sanitize/legacy 迁移），同步 `ui.sort` 为 `prefs.sort_preference`，若当前处于 discovery 且 `hasDiscovery()` 已为 false 则回退 `ui.mode='all'`；
  - 调用 `renderAll()` 刷新列表/摘要/快捷筛选/原因等；不改其它逻辑。
- 验证：
  - `tests/test_my_radar.py` **109 passed**（新增 `test_cross_tab_storage_sync`）。
  - Chrome CDP 跨标签页专项通过：同一 Chrome profile 打开 A/B 两个日报页；A 初始目标条目 bookmark aria-pressed=false、仅看收藏（0），设置 window 哨兵=1；页面 B 写入该条收藏到 localStorage；等待 900ms 后页面 A（未刷新，哨兵仍=1）自动变为目标 bookmark aria-pressed=true、仅看收藏（1）。
  - 回归：每日 29/29 通过。
  - 说明：仅为同一浏览器/同源多标签页同步；不同设备/浏览器仍不同步（页面已有说明）。
  - 生产部署待 ROLE03。
