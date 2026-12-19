# MY-RADAR-001B · 接入 001A 统一技术目录（跨领域技术筛选）

- 服务端读取 `config/my_radar/technologies.json`（001A 的 26 个跨领域技术：电子硬件、模拟前端、DSP、嵌入式软件、AI、网络安全、临床验证等），payload 新增：
  - `technologies_001a`: [{id,label}] 目录（26）
  - 每条 item 新增 `technology_ids_001a` / `technology_labels_001a`：按**事实文本**（title/summary/company/entity_name/source，排除 analysis/unknown 推测字段）用 `_alias_hit` 匹配 labels + synonyms；未命中的保持空，不猜测。
- 前端新增可选维度 `selected_technologies_001a`（默认 []，上限 30，schema_version 1 兼容）：
  - 设置/临时「技术方向」面板新增「跨领域技术（001A，可选）」区，26 个 checkbox 显示本页命中数（如「临床验证（1）」）；与原有 19 领域/41 子技术并行、不替代。
  - 同维度 OR、跨维度 AND；临时 chip「临时技术（001A）：…」；保存/清除/重置/导出/导入/备份均包含字段。
  - 我的模式推荐原因显示「你关注的技术方向（001A）：…」；相关度 +10（对齐 001A tech_explicit 权重 10）。
  - 全部模式沿用既有设计隐藏原因（临时筛选通过 chip/计数反馈）。
- 验证：
  - 本地 2026-12-19 真实日报：26 项目录，事实匹配命中 4 条（clinical_validation/test_metrology/artificial_intelligence/optical_system 各 1 条）；analysis 中的人工智能/临床试验词不会命中（事实范围测试）。
  - `tests/test_my_radar.py` **37 passed**（目录 26、嵌入固件 MCU→embedded_software、analysis-only AI 不命中、UI token）。
  - Chrome CDP 专项 **6/6 通过**：26 checkbox、`临床验证（1）`、临时筛选 rows=1 全部命中、chip、保存为我的关注、刷新后 My 模式 1 条且原因「你关注的技术方向（001A）：临床验证。」、导出包含字段、390px 无溢出。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
