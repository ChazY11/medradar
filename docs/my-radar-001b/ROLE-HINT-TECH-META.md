# MY-RADAR-001B · 模板默认参考提示与卡片 001A 技术标签

- 卡片：enhanceRow 新增 `.mr-tech-meta`，当条目 `technology_labels_001a` 非空时显示「001A技术标签：…」，无标签不显示占位；不改数据/分类/筛选/计数。
- 设置面板：选择岗位模板后显示 `#mr-role-default-hint`：
  - 「当前模板默认参考 — 技术方向：…；领域：…。仅用于排序建议，不会自动关注。」
  - 数据来自 payload `role_defaults`（仅已接入 001A 26 技术与 001B 精确重叠领域；无默认的 platform_default/custom 不显示）
  - 明确「仅用于排序建议，不会自动关注」，与 #1616 的 +5 软建议一致，不让用户误认为已自动关注。
- 验证：
  - `tests/test_my_radar.py` **39 passed**（新增 001A 技术标签/模板提示 token 与 CSS）。
  - Chrome CDP 专项 **4/4 通过**：真实日报 4 条有 001A 技术标签的卡片全部显示 `.mr-tech-meta`；algorithm_engineer 提示含 人工智能/数字信号处理/控制算法/信号质量/临床验证 + 医疗软件与人工智能/患者监护；hardware_engineer 提示含 电子硬件/模拟前端等；platform_default 无提示；390px 无溢出。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
