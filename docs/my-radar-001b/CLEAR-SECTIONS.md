# MY-RADAR-001B · 设置面板各分区「清空已选」按钮

- 背景：设置面板此前只有企业区有「清空已选企业」；产品/产品族、技术方向/001A/关键词、重点事件/重要性规则没有本区清空入口，用户想成批调整只能逐项点 × 或取消勾选（特别是 26 个 001A、41 子技术、31 事件规则）。
- 改进（所有按钮只改 panel.draft 草稿，点击「保存设置」后才持久化；「取消修改」不生效）：
  - 产品区（有已选产品/产品族时显示）`data-clear="products"` 「清空已选产品/产品族」→ 清 selected_products + selected_product_families；
  - 技术区（有任何 domains/technologies/001A/keywords 时显示）`data-clear="tech"` 「清空已选技术方向/001A/关键词」→ 清 selected_domains、selected_technologies、selected_technologies_001a、selected_keywords；
  - 事件区（有 selected_event_types 或非空 priority_rules 时显示）`data-clear="events"` 「清空已选重点事件/重要性规则」→ 清 selected_event_types、priority_rules；保留岗位模板与角色默认参考（模板选择本身不算事件规则）。
  - 企业区原「清空已选企业」保留；卡片/摘要集合不变。
- 验证：
  - `tests/test_my_radar.py` **60 passed**（新增 `test_clear_section_buttons`）。
  - Chrome CDP 清空本区专项 **5/5 通过**：
    - 预置企业 mindray + 产品/产品族/领域/001A/关键词/事件/规则 + 岗位模板 algorithm_engineer；设置面板三按钮均存在，无溢出；
    - 点击产品清空：产品复选框取消、按钮消失；
    - 点击技术清空：无 001A/领域勾选、无关键词 chip、按钮消失；
    - 点击事件清空：事件规则 select 值恢复空、按钮消失；
    - 保存设置：products/families/domains/techA/keywords/events/rules 全部清空；企业 ['mindray'] 与 role_template='algorithm_engineer' 保留；mode=my；无溢出。
  - 每日情报 Chrome 回归 **29/29 通过**。
  - 生产部署待 ROLE03。
