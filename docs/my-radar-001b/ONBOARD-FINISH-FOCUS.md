# MY-RADAR-001B · 首次引导收尾焦点 + step4 跳过保存

- 背景（真实焦点/状态缺陷）：
  1. 步骤 5「查看我的情报」：closePanel 聚焦横幅「设置我的雷达」按钮后 renderAll 隐藏横幅，焦点丢失（落到 body）；
  2. 步骤 5「稍后再设置」：只 closePanel 未 renderAll，完成引导后横幅仍残留显示；
  3. 横幅「跳过」：renderAll 隐藏横幅后焦点丢失；
  4. 步骤 4「跳过本步」只 `panel.step++` 进入总结页，没有像「完成设置」那样保存 prefs/onboarded；总结显示的是未保存草稿，返回后设置丢失且横幅仍在。
- 改进：
  - 步骤 5「查看我的情报」、步骤 5「稍后再设置」、横幅「跳过」在 renderAll 后聚焦当前选中的 mode tab（`#mr-tabs button[aria-selected="true"]`），保持键盘位置；
  - 「稍后再设置」补上 `renderAll()`，保证已保存 onboarded=true 时横幅隐藏；
  - 步骤 4「跳过本步」与「完成设置」同路径保存：draft.onboarded=true → sanitize → recent 合并（最多 12）→ role_template/default_view='my' → savePrefs → step5。
- 验证：
  - `tests/test_my_radar.py` **79 passed**（新增 `test_onboarding_finish_focuses_selected_tab`、`test_onboarding_skip_step4_saves_prefs`）。
  - Chrome CDP 引导收尾专项 **6/6 通过**：
    - 走完 4 步点「完成设置」→ 第 5/4 步 → 「查看我的情报」：面板隐藏、横幅隐藏、activeElement=选中 tab（全部情报）；
    - 重载后走到第 4/4 步点击「跳过本步」：进入第 5/4 步且 localStorage onboarded=true、default_view='my'；再点「稍后再设置」：面板/横幅隐藏、焦点=选中 tab；
    - 重载点横幅「跳过」：onboarded=true、横幅隐藏、焦点=选中 tab。
  - 回归：每日 29/29、焦点 3/3、引导摘要 2/2 通过。
  - 生产部署待 ROLE03。
