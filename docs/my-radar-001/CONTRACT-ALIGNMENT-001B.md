# MY-RADAR-001A ↔ 001B 契约对齐（工程侧已上线能力）

> 事实依据：工程侧 PR #1514 `feat(my-radar-001b): personalized My Radar integrated into daily intelligence` 已合并（2026-12-19 14:25 UTC），在现有 `/daily` 中提供独立 `/daily` 页面内 My Radar。本轮不修改其 UI/本地存储；新增兼容转换模块 `medradar/myradar/compat_001b.py` 并验证。

## 1. 001B 已实现的事实（读取源码）

- 服务端模块：`medradar/radar/my_radar.py`（只读元数据，不保存用户偏好）；`medradar/radar/my_radar_assets.py` 内嵌前端脚本。
- 数据 schema：`medradar.myradar.data.v1`；浏览器存储 key：`medradar.myradar.v1`；`schema_version: 1`。
- 001B 目录规模：21 家企业、11 个技术域（含子技术）、17 个事件类型、6 个模板。
- 偏好字段（localStorage）：`selected_company_ids`、`selected_products`、`selected_domains`、`selected_technologies`、`selected_keywords`、`selected_event_types`、`priority_rules`、`role_template`、`radar_discovery_disabled`、`ignored_event_ids`、`default_view`、`sort_preference` 等。
- 优先级枚举：`must / high / normal / ignore`；001B 模板：`platform_default / rd_engineer / regulatory / product_manager / rd_management / custom`。
- 持久化完全在浏览器 localStorage，服务端不保存 profile；崩溃/存储不可用时回退默认。
- 页面支持 My / All / Discovery 三个视图，发现视图按未选企业 + 已选领域/技术筛选。

## 2. 001A 与 001B 的差异


| 维度 | 001A 后端（本专项） | 001B 已上线页面 |
|---|---|---|
| 企业主表 | 106 canonical 企业（curated + 上游去重 + 生产 observed） | 21 家企业 + 当日 entity |
| 技术域 | 20 一级 / 93 子方向 | 11 技术域（含子技术） |
| 技术标签 | 26 个跨产品技术 + 短词上下文 | 子技术关键词匹配 |
| 事件类型 | 31 类（510k/PMA/De Novo、专利公开/授权、试验状态/结果区分） | 17 类用户友好事件 |
| 岗位模板 | 15 个 | 6 个 |
| Profile 存储 | ProfileStore SQLite（独立表，revision+审计） | 浏览器 localStorage（schema v1） |
| 推荐理由 | matched_rules + 中文原因 + facts/analysis/unknowns | 匹配字段生成的用户可见原因 |
| 企业严格语义 | strict_company 可配置，按母子公司时间边界 | 已选企业精确过滤，未映射子公司不合并 |
| 全局安全 | safety_alerts 独立，不伪装个人命中 | 001B 页面无独立全局安全入口 |

## 3. 兼容映射模块（新增）

`medradar/myradar/compat_001b.py`：

- `prefs_001b_to_profile(prefs, catalogs, profile_id='001b-migration') -> (profile, warnings)`
  - 把 localStorage 001B prefs 转为 001A 校验后的 profile；
  - 企业按映射表转换（`fresenius -> fresenius_medical_care`、`edwards -> edwards_lifesciences` 等）；
  - 领域/子技术按映射表展开（如 `respiratory_anesthesia -> [respiratory_support, anesthesia_equipment]`、`pfa -> [electrode_technology, energy_battery]`）；
  - 事件类型映射到 001A 标准事件；`must/high/normal/ignore -> must_follow/prioritize/normal/not_interested`；
  - 未映射产品保留为 keyword 并产生 warning；未识别的 001B 事件/企业/技术进入 warnings，不静默丢失。
- `profile_to_prefs_001b(profile, catalogs) -> (prefs, warnings)`
  - 反向投影供前端迁移；001A 中存在但 001B 目录没有的 ID 会被列出 warning；
  - 输出字段与 001B schema_version 1 对齐（不写 localStorage，由工程侧决定是否覆盖）。

已补齐 001B 目录中而 001A 原先缺失的 3 家企业：`asahi_int_ecc`、`venus_medtech`、`peijia`；001A 合并企业数由此前 106 增至 109（含上述 3 家 001B 对齐企业）。

## 4. 语义差异与风险（交接注意）

- 001B 的 `selected_products` 是用户输入字符串，001A 的 `product_ids` 仅旗舰产品 ID；映射器把未识别产品放为 keyword，不伪造产品 ID。
- 001B 的 `ignored_event_ids` 未映射到 001A profile（001A 当前是事件类型/词级 not_interested，非单事件 ID 屏蔽）；需要产品或后续版本支持时再扩展为 `ignored_event_ids` 字段，避免静默丢失。
- 001B 的 `radar_discovery_disabled` 映射到 001A `discovery_enabled = not ...`；两套发现定义不同（001B 基于未选企业+选领域；001A 另有显式 discovery 规则/严格企业分离），联调时应以页面可见结果对比。
- 001B 优先级 `must/high/normal/ignore` 与 001A `must_follow/prioritize/normal/not_interested` 对应；001B 无企业级优先级，因此映射不虚构 priority_company_ids。
- 001B 是当前生产 `/daily` 用户可见实现；001A 后端能力更强，但尚未替换 001B UI。不得在没有回归对比的情况下直接覆盖 localStorage 或改 001B 的目录规模。

## 5. 推荐接入顺序

1. 工程侧在 001B prefs 保存/迁移前调用 `prefs_001b_to_profile`，把 profile 送入 001A feed 做**影子对比**（个人列表/发现/理由/计数），不改变现有 UI。
2. 确认 8 个场景与真实用户样本无差异或差异可解释后，再把 001A 的推荐理由/安全提示/更多企业目录接入页面。
3. 若迁移到 ProfileStore，保留 `medradar.myradar.v1` 原数据并记录 schema 版本；失败时回退 001B prefs。

## 6. 测试与验证

- 新增 `test_001b_prefs_compatibility_mapping`：验证企业/领域/技术/事件/优先级/角色/发现开关双向映射及 warnings 逻辑。
- 当前测试总数 26 项，全部通过。

