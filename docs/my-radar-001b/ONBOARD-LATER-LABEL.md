# MY-RADAR-001B · 引导完成步次按钮文案「稍后再设置」→「稍后查看」

- 背景：onboarding 第 4 步「完成设置」时已 `prefs.onboarded=true; prefs.default_view='my'; savePrefs(prefs)` 并进入第 5 步完成摘要；此时底部第二按钮仍叫「稍后再设置」，但设置其实已经保存，文案误导用户以为尚未保存/稍后才生效。
- 改进：将第 5 步次按钮文案改为「稍后查看」（`var close=el('button','mr-btn','稍后查看');`）；点击行为不变：仅 `closePanel(); renderAll();` 并把焦点移到当前选中 tab，不切换视图、不修改 prefs；主按钮「查看我的情报」行为不变。
- 验证：
  - `tests/test_my_radar.py` **114 passed**（新增 `test_onboard_later_label_is_accurate`：断言新文案存在且旧「稍后再设置」不再出现）。
  - 本地 Chrome 回归：每日 29/29、引导收尾焦点 6/6（已更新本地测试按钮选择器为「稍后查看」）、引导摘要 2/2、focus 3/3 通过。
  - 说明：本地 `prod_onboard_finish_focus_test.mjs` 仍按旧文案「稍后再设置」测试已部署生产；待 ROLE03 部署本 PR 后需同步更新 prod 测脚本再复验。
  - 生产部署待 ROLE03。
