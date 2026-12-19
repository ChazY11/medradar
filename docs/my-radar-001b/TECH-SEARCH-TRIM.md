# MY-RADAR-001B · 技术搜索统一 trim 空白

- 背景：`#mr-tech-q` 搜索对 001A 与关键词搜索使用 `trim()`，但领域/子技术过滤（初始渲染与 input 事件）直接使用原值：输入 ` 心电 ` 无法命中领域、纯空格 `'   '` 会隐藏全部领域并错误显示 no-hit 提示。
- 修复：
  - 初始渲染：`_domQ=(panel.techSearch||'').trim().toLowerCase()`，领域/子技术匹配使用 `_domQ`；
  - input 事件：`_tq=(t.value||'').trim().toLowerCase()`，领域 `.mr-sec` 显隐与 `#mr-tech-nohit` 判断均使用 `_tq`；`panel.techSearch` 仍保存原值（与 001A/关键词行为一致）；
  - 001A 侧原本已 trim，行为不变；不改选中/保存。
- 验证：
  - `tests/test_my_radar.py` **70 passed**（新增 `test_tech_search_trims_whitespace`；同步更新 `test_tech_search_no_domain_hint` 的 trimmed 条件 token）。
  - Chrome CDP 技术搜索专项 **7/7 通过**：
    - 原有 5 项（默认 26/19；临床验证 001A 1 + 领域 no-hit；zzz 两 no-hit；心电 领域 2；清空恢复）全部通过；
    - `'  心电  '`：领域可见 2、领域 no-hit 隐藏；
    - `'   '`：领域 19、001A 26、领域与 001A 两提示隐藏、无溢出。
  - 每日主流程 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
