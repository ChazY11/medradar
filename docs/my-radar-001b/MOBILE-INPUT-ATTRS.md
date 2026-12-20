# MY-RADAR-001B · 移动端搜索输入键盘优化（enterkeyhint / autocapitalize / spellcheck）

- 背景：`#mr-q`、`#mr-co-q`、`#mr-tech-q` 为搜索框、`#mr-kw-input` 为关键词/型号输入；未声明移动键盘提示：移动浏览器可能显示「前往/完成」而非「搜索」，并可能自动首字母大写或拼写纠正（PPG、SpO2、PFA、公司英文名等易被改写）。
- 改进（仅 HTML 属性）：
  - `#mr-q`：`enterkeyhint="search" autocapitalize="off" spellcheck="false"`；
  - `#mr-co-q`、`#mr-tech-q`：`enterkeyhint="search" autocapitalize="off" spellcheck="false"`；
  - `#mr-kw-input`：`autocapitalize="off" spellcheck="false"`（保持文本输入与 60 字上限）；
  - 不改输入逻辑/事件/样式。
- 验证：
  - `tests/test_my_radar.py` **102 passed**（新增 `test_mobile_keyboard_hints_on_search_inputs`）。
  - Chrome CDP（390px 移动模拟）属性专项 **2/2 通过**：主搜索 enterkeyhint=search/cap=off/spell=false；面板 `#mr-co-q`、`#mr-tech-q` 同样三项，`#mr-kw-input` cap/spell off。
  - 回归：每日 29/29 通过。
  - 说明：真实 iPhone/Android/微信内置键盘行为仍未在真机验证（仅 Chrome 移动模拟与属性检查）。
  - 生产部署待 ROLE03。
