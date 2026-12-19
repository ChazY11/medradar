# MY-RADAR-001B · 技术方向搜索实时过滤 001A 技术目录

- 背景：设置面板「技术方向与研发关键词」搜索框 `#mr-tech-q` 只对领域/子技术小节做 DOM 显隐；001A 技术区块（`#mr-sec-tech-a`）是兄弟节点，搜索不会过滤 26 项 001A 目录，用户输入「临床验证」仍看到全部 26 项。
- 改进（保持输入时不重渲染、光标稳定）：
  - 001A 技术 label 始终渲染并带 `data-ta-search`（label+id 小写）；初始渲染按 `panel.techSearch` 设置 `style.display` 与计数；
  - 无匹配提示 `#mr-tech-a-nohit`「没有匹配的 001A 技术。」按搜索/命中状态显示；
  - `mr-tech-q` 的 input 事件在原有领域显隐后，同步对 001A labels 按 `data-ta-search` 实时显隐，并切换 no-hit 提示；清空恢复全部 26 项。
  - 不改选中状态/保存数据。
- 验证：
  - `tests/test_my_radar.py` **64 passed**（新增 `test_tech_search_filters_001a_catalog`）。
  - Chrome CDP 技术搜索专项 **4/4 通过**：
    - 默认可见 26 项 001A；
    - 输入「临床验证」：可见 1 项，label 文本「临床验证（1）」，no-hit 提示 display=none；
    - 输入「zzz-no-tech」：可见 0 项，显示「没有匹配的 001A 技术。」；
    - 清空搜索：恢复可见 26 项，no-hit 提示隐藏；全程无溢出。
  - 每日主流程 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
