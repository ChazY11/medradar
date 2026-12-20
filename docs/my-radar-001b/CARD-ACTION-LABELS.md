# MY-RADAR-001B · 卡片操作区 group 语义与带条目上下文的 aria-label

- 背景：每日列表每张卡片有 7 个重复文本操作（查看详情/原始文件/关注企业/关注技术/收藏/不感兴趣/减少此类推荐），读屏器按按钮 Tab 时只能反复听到「收藏」「查看详情」等，缺少所属条目上下文；动作区也无分组语义。
- 改进：
  - 新增 `actionContext(it)`：优先公司名，否则 summary/title，压缩空白并截断 24 字加省略号；
  - `enhanceRow` 的 `.mr-actions` 添加 `role="group" aria-label="情报操作"`；
  - 原始文件链接 aria-label=`原始文件：<context>`；
  - `updateActions` 为动态按钮设置带状态文本的 aria-label：`关注企业/已关注企业：…`、`关注技术/已关注技术：…`、`收藏/已收藏：…`、`不感兴趣/已标记不感兴趣：…`；静态按钮：`查看详情：…`、`减少此类推荐：…`；状态切换后 aria-label 随文本更新；
  - 不改任何业务逻辑/文本/焦点行为。
- 验证：
  - `tests/test_my_radar.py` **99 passed**（新增 `test_card_actions_have_context_aria_labels`）。
  - Chrome CDP 卡片标签专项 **2/2 通过**：
    - 首行卡片动作区 role=group、aria-label=情报操作；7 个动作 aria-label 均为对应前缀 + 条目标题上下文（如「收藏：Grail多癌种血液检测获FDA批准，自费价降至…」）；
    - focus 收藏按钮点击后：aria-label 更新为「已收藏：…」、aria-pressed=true、activeElement 仍为按钮。
  - 回归：每日 29/29、卡片切换 aria 5/5 通过。
  - 生产部署待 ROLE03。
