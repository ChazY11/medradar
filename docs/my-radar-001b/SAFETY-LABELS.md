# MY-RADAR-001B · 平台安全提醒列表的上下文 aria-label

- 背景：安全提醒列表每项都有重复按钮「在日报中定位」与链接「原始文件」，无条目上下文；读屏器 Tab 时只能听到重复文本（卡片操作已在上轮加 aria-label）。
- 改进（renderAll 安全列表 HTML）：
  - 原始文件链接（有 URL 时）增加 `aria-label="原始文件：<label>"`（`label` 为已有 cjk summary 或 title，统一 esc() 转义）；
  - 「在日报中定位」按钮增加 `aria-label="在日报中定位：<label>"`（esc 转义）；
  - 不改列表结构、按钮文本、定位/展开焦点逻辑。
- 验证：
  - `tests/test_my_radar.py` **100 passed**（新增 `test_safety_locate_and_source_context_labels`）。
  - Chrome CDP 安全标签专项 **2/2 通过**：展开安全列表后，定位按钮 aria-label=「在日报中定位：MHRA一类召回UNIPHYLLIN缓释片两批，释放过快」、原始文件链接 aria-label=「原始文件： MHRA…」（前缀正确且含条目上下文）。
  - 回归：每日 29/29、安全提醒焦点 3/3、安全提醒 5/5 通过。
  - 生产部署待 ROLE03。
