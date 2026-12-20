# MY-RADAR-001B · 引导完成页标题不再显示「第 5/4 步」

- 背景：首次引导共 4 步 + 第 5 步设置摘要/完成页；`panelTitle()` 原逻辑 `'第 '+panel.step+'/4 步'` 在第 5 步显示「设置我的雷达 · 第 5/4 步」，分母与分子矛盾，用户可见困惑。
- 改进：`panelTitle()` 在 `panel.mode==='onboard'` 时：`panel.step>=5` 返回「设置我的雷达 · 设置完成」；1–4 步保持「设置我的雷达 · 第 N/4 步」；不改任何引导保存/焦点逻辑。
- 验证：
  - `tests/test_my_radar.py` **94 passed**（新增 `test_onboard_summary_title_says_complete`）。
  - 更新本地 Chrome 测试期望（`onboard_finish_focus_test` 2 处、`onboard_summary_test` 1 处改为「设置完成」）并运行：引导收尾焦点 **6/6 通过**（含第 5 步标题、查看我的情报/稍后再设置/横幅跳过焦点等）；引导摘要全维度 **2/2 通过**（9 个维度文案 + 标题 + 无溢出）。
  - 回归：每日 29/29 通过。
  - 说明：本地 `prod_onboard_*` 脚本仍按生产旧文案断言，待 ROLE03 部署本 PR 后同步更新并线上复验。
  - 生产部署待 ROLE03。
