# MY-RADAR-001A ↔ 001B 契约对齐（工程侧已上线能力）

> 事实依据：工程侧 PR #1514 `feat(my-radar-001b): personalized My Radar integrated into daily intelligence` 已合并（2026-12-19 14:25 UTC），在现有 `/daily` 中提供独立 `/daily` 页面内 My Radar。本轮不修改其 UI/本地存储；新增兼容转换模块 `medradar/myradar/compat_001b.py` 并验证。

## 1. 001B 已实现的事实（读取源码）

- 服务端模块：`medradar/radar/my_radar.py`（只读元数据，不保存用户偏好）；`medradar/radar/my_radar_assets.py` 内嵌前端脚本。
- 数据 schema：`medradar.myradar.data.v1`；浏览器存储 key：`medradar.myradar.v1`；`schema_version: 1`。
- 001B 当前目录规模（截至 2026-12-20 main）：**109 家企业、19 个技术域（含子技术）、31 个 canonical 事件类型、20 个角色/优先级模板**。历史：初始为 21 企业 / 11 域 / 17 事件 / 6 模板；后续 #1539/#1541/#1543 已扩展到当前规模。
- 偏好字段（localStorage）：`selected_company_ids`、`selected_products`、`selected_domains`、`selected_technologies`、`selected_keywords`、`selected_event_types`、`priority_rules`、`role_template`、`radar_discovery_disabled`、`ignored_event_ids`、`default_view`、`sort_preference` 等。
- 优先级枚举：`must / high / normal / ignore`；001B 模板当前 20 个：平台默认、研发工程师、注册法规、产品经理、研发管理、完全自定义，以及硬件/嵌入式/算法/结构/材料/传感器/测试验证/系统/生产工艺/临床研究/注册法规工程师/质量经理/技术情报/研发总监等（历史 6 个 legacy 模板 ID 仍兼容）。
- 001B 事件 ID 已通过 #1543 与 001A canonical 31 类对齐（`my_radar_events.py`，旧 17 类通过 legacy map 兼容）；#1546/#1549 已修复试验结果/状态误标。
- 持久化完全在浏览器 localStorage，服务端不保存 profile；崩溃/存储不可用时回退默认。
- 页面支持 My / All / Discovery 三个视图，发现视图按未选企业 + 已选领域/技术筛选。

## 2. 001A 与 001B 的差异


| 维度 | 001A 后端（本专项） | 001B 已上线页面 |
|---|---|---|
| 企业主表 | 109 canonical 企业（curated + 上游去重 + 生产 observed） | 109 家（原 21 + 001A 扩展 88）+ 当日 entity |
| 技术域 | 20 一级 / 93 子方向 | 19 技术域（原 11 + 新增 8）+ 25 子技术 |
| 技术标签 | 26 个跨产品技术 + 短词上下文 | 子技术关键词匹配 |
| 事件类型 | 31 类 canonical（510k/PMA/De Novo、专利公开/授权、试验状态/结果区分） | 31 类 canonical（与 001A ID 对齐；旧 17 类 legacy map 兼容） |
| 岗位模板 | 15 个 | 20 个（含 6 个 legacy/扩展模板） |
| Profile 存储 | ProfileStore SQLite（独立表，revision+审计） | 浏览器 localStorage（schema v1） |
| 推荐理由 | matched_rules + 中文原因 + facts/analysis/unknowns | 匹配字段生成的用户可见原因 |
| 企业严格语义 | strict_company 可配置，按母子公司时间边界 | 已选企业精确过滤，未映射子公司不合并 |
| 全局安全 | safety_alerts 独立，不伪装个人命中 | 001B 页面无独立全局安全入口 |

## 3. 兼容映射模块（新增）

`medradar/myradar/compat_001b.py`：

- `prefs_001b_to_profile(prefs, catalogs, profile_id='001b-migration') -> (profile, warnings)`
  - 同时支持 001B 旧版 prefs 与当前 canonical prefs；
  - 企业：当前 001B canonical ID 直接透传（如 `united_imaging`、`jiuqiang_biotech`）；仅对旧 ID 做 legacy 转换（`fresenius -> fresenius_medical_care`、`edwards -> edwards_lifesciences`）；
  - 领域：当前 8 个新增域直接透传；旧 11 域按映射展开（如 `respiratory_anesthesia -> [respiratory_support, anesthesia_equipment]`）；
  - 子技术：旧 13 个子技术映射到 001A tech；当前 `domain__subtech` 形式的新子技术保留其父域（例如 `surgical_robotics__robotic_platform -> surgical_robotics`）并产生 warning，不能精确到 001A 技术时不伪造；
  - 事件类型：31 类 canonical ID 直接透传；旧 17 类 legacy 映射到 canonical；`must/high/normal/ignore -> must_follow/prioritize/normal/not_interested`；
  - 角色模板：当前 20 个模板 ID 支持 direct（如 `algorithm_engineer`、`regulatory_affairs`、`rd_director`），旧 6 个模板仍按 legacy 映射；
  - 未映射产品保留为 keyword 并产生 warning；未识别的 001B 事件/企业/技术进入 warnings，不静默丢失。
- `profile_to_prefs_001b(profile, catalogs) -> (prefs, warnings)`
  - 反向投影供前端迁移：当前输出 canonical 事件 ID、当前模板 ID、直接公司/领域 ID，旧 ID `edwards/fresenius` 做反向兼容；
  - 001A 中存在但 001B 目录没有的 ID / 无法精确映射的 001A 技术会列出 warning；
  - 输出字段与 001B schema_version 1 对齐（不写 localStorage，由工程侧决定是否覆盖）。

已补齐 001B 目录中而 001A 原先缺失的 3 家企业：`asahi_int_ecc`、`venus_medtech`、`peijia`；001A 合并企业数由此前 106 增至 109（含上述 3 家 001B 对齐企业）。

## 4. 语义差异与风险（交接注意）

- 001B 的 `selected_products` 是用户输入字符串，001A 的 `product_ids` 仅旗舰产品 ID；映射器把未识别产品放为 keyword，不伪造产品 ID。
- ~~001B 的 `ignored_event_ids` 未映射到 001A profile~~（已解决，第 31 轮）：001A profile 新增 `ignored_event_ids`，单条事件硬排除出个人/发现；全局重大安全提示独立计算，不被个人忽略过滤掉；`prefs_001b_to_profile` / `profile_to_prefs_001b` 已双向保留该字段。
- 001B 的 `radar_discovery_disabled` 映射到 001A `discovery_enabled = not ...`；两套发现定义不同（001B 基于未选企业+选领域；001A 另有显式 discovery 规则/严格企业分离），联调时应以页面可见结果对比。
- 001B 优先级 `must/high/normal/ignore` 与 001A `must_follow/prioritize/normal/not_interested` 对应；001B 无企业级优先级，因此映射不虚构 priority_company_ids。
- 001B 是当前生产 `/daily` 用户可见实现；001A 后端能力更强，但尚未替换 001B UI。不得在没有回归对比的情况下直接覆盖 localStorage 或改 001B 的目录规模。

## 5. 推荐接入顺序

1. 工程侧在 001B prefs 保存/迁移前调用 `prefs_001b_to_profile`，把 profile 送入 001A feed 做**影子对比**（个人列表/发现/理由/计数），不改变现有 UI。
2. 确认 8 个场景与真实用户样本无差异或差异可解释后，再把 001A 的推荐理由/安全提示/更多企业目录接入页面。
3. 若迁移到 ProfileStore，保留 `medradar.myradar.v1` 原数据并记录 schema 版本；失败时回退 001B prefs。

## 6. 测试与验证

- 既有 `test_001b_prefs_compatibility_mapping`：旧 17 事件/6 模板/旧领域映射与 warnings。
- 新增 `test_001b_current_canonical_prefs_compat`：当前 canonical 31 事件、20 模板、109 企业、19 域、new subtech 父域回退、反向映射。
- 001A 测试总数 **27 项，全部通过**（001B 页面自身测试 12 项通过）。


## 第 30 轮更新：兼容层跟进 001B 最新 canonical 结构

- 工程侧已合并 #1539（企业 109）、#1541（技术域 19）、#1543（31 类 canonical 事件 + 20 模板）、#1546/#1549（试验分类修复）。
- 本轮更新 `compat_001b.py`：旧 prefs 与当前 prefs 均可转换；当前 canonical ID 直接透传，旧 ID 保留 legacy 兼容；新增域直接透传；新子技术按父域回退并 warning；role 模板支持 20 个当前 ID；反向迁移输出 canonical ID。
- 更新测试到 27 项，全部通过；未改 001B UI/localStorage/prefs schema。

## 第 31 轮更新：支持 001B 单事件忽略

- `profile.py` 新增 `ignored_event_ids` 校验与去重（最多 80 字符/项）；`PersonalizationEngine` 将被忽略事件硬排除出 personal/discovery，并记录在 excluded（reason=用户已忽略该事件）。
- `build_feed` 全局重大安全提示（product_recall/safety_alert + 原始 importance>=4）改为在个人硬过滤之前独立计算，因此用户忽略单条事件不会隐藏平台级安全提示。
- `compat_001b` 已双向保留 `ignored_event_ids`。
- 001A 测试 **28 项通过**。

## 第 36 轮更新：鱼跃同步与生产复测

- 001B 企业目录 `my_radar_companies.py` 新增 `yuwell`（鱼跃医疗），与 001A 企业主表同步；代码 curated 110 家（生产部署前仍为 109）。
- 生产已部署 default_view 修复；CDP 复测：保存后刷新默认停留在“我的情报”，偏好完整保留，发现 3 条，全部 50 条；001B 测试 17 项通过。

## 第 37 轮更新：001A/001B 全局安全通道口径

- 001B #1567 已上线独立“平台安全提醒”通道：展示所有带 `product_recall` / `safety_alert` / `adverse_event_signal` 标签者，不限 importance；不因个人“不感兴趣”隐藏；生产 15 天 622 行样本行级命中 112 行（含重复、多标签事件）。
- 001A `build_feed.safety_alerts`：仅 `product_recall` / `safety_alert` / `adverse_event_signal` 且原始 industry importance ≥4（高严重度阈值）；同一 15 天唯一事件口径：高严重度安全提示 19 个（召回18 + 安全警告1；高重要性不良事件0），另有低重要性召回/安全警告17个不进入高严重度通道。
- 001A 与 001B 均将安全提示独立于个人过滤（不因 `not_interested`、屏蔽词、`ignored_event_ids` 或 hard filter 而隐藏）；001B 通道更宽（全部安全标签），001A 更严（高严重度）。产品侧若要求完全一致的条数，需要决定是否统一 importance 阈值与 adverse_event_signal 是否全量展示。
- 001A 测试新增：高重要性 adverse_event_signal 进入 safety_alerts；不感兴趣事件类型仍在 global safety 中展示；测试总数 **31 项通过**。

## 第 38 轮更新：001B payload 透传产品码与产品家族

- 001B `my_radar.py` 复用现有 `config/product_families.json` / `product_catalog_zh.json`，在 payload item 新增只读字段：`product_codes`、`product_family_ids`、`product_family_matches`（含 family_id/family_name_zh/category/catalog_name_zh/provenance/resolved）。
- 生产 15 天样本：622 行中 164 行带结构化 product_code；其中 163 行解析到产品家族（编码行解析率 99.4%，占全部行 26.2%）。没有 product_code 的行保持空数组，不猜测产品家族。
- 001B UI 尚未使用新字段（本轮只改服务端元数据与测试），前端可利用这些字段实现产品家族筛选/稳定关注。
- 001B 测试 19 项通过（新增 DRS -> mon_patient 患者监护、无 product_code 空值测试）。

## 第 42 轮更新：001B NMPA 注册证变更/延续分类对齐

- 发现：001B `classify_event` 的 `APPROVAL_RE` 包含“注册证”，导致“注册证变更/延续注册”公告同时命中 `regulatory_clearance_other` 与 `regulatory_change_other`，且 `CANON_ORDER` 让 clearance 抢先，误归为许可。
- 修复：新增 `REG_CHANGE_RE`（变更注册/延续注册/注册证变更/注册变更/延续注册证/注销/撤销），命中时归 `regulatory_change_other` 且不再添加 `regulatory_clearance_other`；“取得/获得注册证/注册证获批”仍归 `regulatory_clearance_other`，与 001A 第34轮口径一致。
- 生产 15 天 622 行：001B `regulatory_clearance_other` **48 → 42**、`regulatory_change_other` **36 → 42**（6 行归位）；其他事件分布不变。
- 001B 测试 **25 项通过**（新增注册证获批/变更/延续/变更备案回归）；001A 测试 34 项通过。

## 第 45 轮更新：001B 辅助标签误命中收紧

- 真实生产样例：普门科技（688389）“取得医疗器械注册证”公告主类型正确为 `regulatory_clearance_other`，但辅助 tags 误带 `acquisition` 与 `financial_report`。
- 根因：001B 分类文本包含 `analysis`、`unknown`；“涉及合并范围产品线”命中 `MNA_RE` 的裸“合并”，“未披露产品类别与对业绩的影响”命中 `FINANCIAL_RE` 的裸“业绩”。
- 修复：
  - `MNA_RE` 去掉裸“合并”，改为“公司/企业/业务/股权/资产/项目合并、吸收合并、合并协议/案/交易/计划、acquisition/acquire/merger/buyout/takeover”；
  - `FINANCIAL_RE` 去掉裸“业绩”，改为“业绩预告/快报/报告/发布/增长、年度业绩、季度业绩、财报/营收/收入/利润/股息、revenue/earnings/dividend/profit/guidance/亏损”。
- 验证：普门科技注册证条目不再带 acquisition/financial_report tags；真实 `Company announces acquisition of startup`、`annual revenue and earnings guidance`、`年度业绩预告` 仍正常命中；001B 测试 **28 项通过**。
