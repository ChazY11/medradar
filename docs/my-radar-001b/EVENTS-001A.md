# MY-RADAR-001B · 001A 统一事件类型与岗位模板接入

- 事件类型从第一版 17 个升级为 **MY-RADAR-001A 统一目录的 31 个**（`config/my_radar/event_types.json`）：FDA 510(k)/PMA/De Novo、其他监管变化/许可、产品召回、安全警告、不良事件信号、专利公开/授权、论文发表、临床试验启动/结果/状态变化、指南/标准更新、收购/投资/合作/融资/财务报告、组织人员/生产制造/供应链变化、展会与市场、新产品发布/新型号/升级/停产、新技术披露、其他。
- 模板从 6 个保留并扩展为 **20 个**：原有平台默认、研发工程师、注册法规、产品经理、研发管理、完全自定义（ID 保留），新增 001A 的 14 个岗位角色（硬件、嵌入式软件、算法、结构、材料、传感器、测试验证、系统、生产工艺、临床研究、注册法规工程师、质量管理、技术情报、研发总监）。角色默认事件为“优先展示”，重点事件为“必须关注”。
- 分类器 `classify_event()` 输出 001A canonical 事件 ID 与多标签；旧代码/旧 localStorage 的 17 个事件 ID 通过 `LEGACY_EVENT_MAP` 自动迁移到 001A ID（如 recall→product_recall、patent→patent_publication、merger→acquisition、competitor_new_product→new_product_launch），现有用户偏好不丢。
- `my_radar_events.py` 为静态嵌入数据（不依赖运行时读取 config 路径），不修改 daily.py/本地存储 schema；`my_radar.py` 的 `legacy_event_map` 随页数据下发，前端 sanitize 时迁移未知旧 ID。
- 验证：`tests/test_my_radar.py` **9 passed**；Chrome headless CDP 完整验收 **29/29 通过**（首设/持久化/搜索/筛选/空状态/临时筛选/收藏/移动端多视口无溢出/44px/关闭面板）；本地筛选平均 0.44ms，My Radar 数据 JSON 107,973 bytes。
- 生产当时仍部署 653d3625（事件 17/模板 6、领域 11）；本改动与 #1541（19 领域）需部署后复验生产。

## 分类精度修复（移植 #1544 到 001A 事件体系）

- 仅有明确结果信号（结果/results/主要终点达到/topline/readout）才标记 `clinical_trial_results`。
- 试验注册记录（kind=trial / NCT / ClinicalTrials.gov）默认 `clinical_trial_started`；临床观察/研究协议无结果信号归 `other`。
- 通用技术/型号/标准标签保留用于筛选，但不能抢占临床条目主类型；召回/安全等强信号仍优先。
- 本地测试：tests/test_my_radar.py 11 passed。
