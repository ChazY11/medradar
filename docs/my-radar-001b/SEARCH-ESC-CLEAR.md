# MY-RADAR-001B · 主搜索框 Esc 清空查询并保持焦点

- 背景：主日报搜索 `#mr-q` 仅绑定 input 事件；按 Esc 无响应。设置/引导面板内 Esc 已有分层清空逻辑，但主搜索框需要手动全选删除。
- 改进：`#mr-q` 增加 keydown 处理：当 `e.key==='Escape'` 且（输入框有值或 `ui.query` 有值）时 `preventDefault()`、清空 `this.value` 与 `ui.query`、调用 `renderAll()`；焦点留在搜索框；空查询按 Esc 不产生任何变化；不影响面板 Esc 清空/关闭逻辑。
- 验证：
  - `tests/test_my_radar.py` **91 passed**（新增 `test_main_search_escape_clears_query`）。
  - Chrome CDP 搜索 Esc 专项 **3/3 通过**：
    - 搜索框输入 zzzz-no-such 并派发 input → 可见行 0、空状态出现（当前筛选没有匹配结果）；
    - focus 搜索框派发 Esc → value=''、activeElement 仍为 `#mr-q`、可见行恢复 50、empty 隐藏、无溢出；
    - 空查询再次 Esc → value 仍空、焦点仍在搜索框、50 行保持不变。
  - 回归：每日 29/29、面板 Esc 分层清空 6/6 通过。
  - 生产部署待 ROLE03。
