# MY-RADAR-001B · 面板打开期间的跨标签页存储变更延迟到关闭后应用

- 背景：#1811 的 storage 监听在 `panel.open` 时直接 return，避免打断正在编辑的设置草稿；但如果另一标签页修改了偏好，本页关闭面板后内存 prefs 仍陈旧，刷新前不会同步。
- 改进：
  - 抽出 `syncPrefsFromStorage()`：`prefs=loadPrefs(); ui.sort=prefs.sort_preference||ui.sort; if(ui.mode==='discovery'&&!hasDiscovery())ui.mode='all'; renderAll();`；
  - storage 事件：`e.key===STORE` 且面板打开时仅设置 `_pendingStorage=true`（不 render、不打断草稿）；面板关闭时还原 `prefs`（保留当前未保存草稿丢弃语义）并调用同步；
  - `closePanel()`：若有 pending 先同步，再聚焦 opener；若 opener 因 renderAll 重建而失联导致焦点落 body，回退聚焦当前选中 `#mr-tabs` tab（既有 opener 正常时行为不变）。
- 验证：
  - `tests/test_my_radar.py` **111 passed**（新增 `test_pending_cross_tab_sync_applies_after_panel_close`；更新旧 `test_cross_tab_storage_sync` 监听 token）。
  - Chrome CDP 双标签专项通过（同一 profile A/B）：A 打开设置面板（panel open=true）；B 写入目标条目收藏；等待 600ms 面板仍保持打开（A 未被 storage 事件打断）；A 点击关闭后（哨兵仍=1，无刷新）目标 bookmark aria-pressed=true、仅看收藏（1）、面板隐藏、焦点非 body。
  - 回归：每日 29/29、跨标签同步 1/1、设置存储失败 3/3、focus 3/3、引导收尾焦点 6/6 通过。
  - 生产部署待 ROLE03。
