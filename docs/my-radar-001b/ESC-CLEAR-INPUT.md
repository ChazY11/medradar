# MY-RADAR-001B · 设置面板 Esc：输入有值先清空，再按才关闭

- 背景：设置面板全局 Esc 处理直接 `closePanel()`，在技术搜索 `#mr-tech-q`、企业搜索 `#mr-co-q` 或关键词输入 `#mr-kw-input` 输入中途按 Esc 会立即关闭设置并丢失未保存草稿（不是预期的清空输入）。
- 改进：
  - 文档级 keydown 的 Escape 分支先检查 `e.target`：若目标为 `mr-tech-q` / `mr-co-q` / `mr-kw-input` 且 `value` 非空，则 preventDefault、`value=''`；技术/企业搜索 dispatch `input` 事件以刷新过滤与 no-hit 提示；关键词输入仅清空；面板保持打开（草稿不丢）。
  - 输入为空或焦点在其它控件时，Esc 仍按原逻辑关闭面板（不改 Tab 焦点陷阱、不改变关闭恢复 opener 焦点）。
- 验证：
  - `tests/test_my_radar.py` **75 passed**（新增 `test_escape_clears_panel_inputs_before_close`）。
  - Chrome CDP Esc 专项 **6/6 通过**：
    - 技术搜索输入「心电」（领域 2 可见）→ Esc：面板保持打开、输入清空、领域恢复 19、领域 no-hit 隐藏；
    - 企业搜索「zzzz-nohit」（0 行）→ Esc：面板保持、输入清空、列表恢复（120 行）。
    - 关键词输入 'abc' → Esc：面板保持、输入清空；
    - 输入已空再按 Esc：面板关闭（hidden）。
  - 每日主流程 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
