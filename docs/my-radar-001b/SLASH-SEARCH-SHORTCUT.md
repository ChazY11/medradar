# MY-RADAR-001B · 键盘快捷键 `/` 聚焦日报搜索 + 统计原子播报

- 背景：日报搜索 `#mr-q` 只能通过 Tab/点击到达；结果统计 `#mr-stats` 已有 `aria-live=polite`，但未声明 `aria-atomic`，读屏器可能只播报变化片段。
- 改进：
  - `#mr-q` 增加 `aria-keyshortcuts="/"`，placeholder 改为「在当前结果中搜索（按 / 聚焦）」；
  - 全局 keydown：`/`（无 Ctrl/Meta/Alt；面板未打开；事件目标不是 INPUT/TEXTAREA/SELECT/contentEditable）时 `preventDefault` 并 focus+select `#mr-q`；输入框内输入 `/`、面板打开时完全不干扰；
  - `#mr-stats` 增加 `aria-atomic="true"`，结果统计更新时整段播报。
- 验证：
  - `tests/test_my_radar.py` **90 passed**（新增 `test_slash_shortcut_focuses_search`）。
  - Chrome CDP 快捷键专项 **4/4 通过**：
    - 属性：aria-keyshortcuts=`/`、placeholder 含「按 / 聚焦」、stats aria-atomic=true 且 aria-live=polite；
    - 焦点在 `#mr-open` 按钮时派发 `/` keydown → activeElement=`INPUT#mr-q`；
    - 焦点在 `#mr-q`（值 abc、光标 0）时派发 `/` → 值仍 abc、光标 0、仍聚焦搜索框（不劫持）；
    - 打开设置面板、焦点在 `#mr-panel-close` 时派发 `/` → 焦点仍为该按钮、未跳到搜索框、面板保持打开。
  - 回归：每日 29/29 通过。
  - 生产部署待 ROLE03。
