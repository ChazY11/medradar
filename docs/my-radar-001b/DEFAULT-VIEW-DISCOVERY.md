# MY-RADAR-001B · 点击雷达发现不再覆盖默认视图（避免 my→all 丢失）

- 背景：tab 点击 handler 原为 `ui.mode=m; prefs.default_view=m; savePrefs(prefs); renderAll();`。点击 discovery 会把 `default_view` 保存为 `'discovery'`；但加载时 sanitize 只接受 `raw.default_view==='my'?'my':'all'`，于是：用户原先保存的默认视图 `my` 在点击 discovery 后被覆盖，刷新/下次打开退化为 `all`。
- 修复：仅 my/all tab 持久化默认视图：`ui.mode=m; if(m!=='discovery'){prefs.default_view=m;savePrefs(prefs);} renderAll();`；discovery 仍可正常切换/查看，内存 ui.mode 切到 discovery 但不写坏 default_view；my/all 持久化行为不变。
- 验证：
  - `tests/test_my_radar.py` **107 passed**（新增 `test_discovery_tab_does_not_overwrite_default_view`）。
  - Chrome CDP 默认视图专项 **5/5 通过**：
    - 预置 default_view=my + 001A clinical_validation：初始 mode=my、localStorage default_view=my；
    - 点击 discovery tab → mode=discovery、localStorage default_view 仍为 my；
    - reload → 恢复 mode=my（旧实现会变 all）；
    - 点击 all tab → mode=all、default_view=all；
    - reload → 恢复 mode=all。
  - 回归：每日 29/29、发现 001A 2/2、发现 7/7、引导收尾焦点 6/6 通过。
  - 生产部署待 ROLE03。
