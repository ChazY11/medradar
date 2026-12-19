# MY-RADAR-001A · 数据契约 v1（供工程建设 Agent 对接）

> 版本：`my-radar.contract.v1`（企业目录加载时自动合并现有 companies_device.json；不修改上游文件）（逻辑实现版本由 `classification_version` 输出）。这是配合现有 daily / watchlist 的**新增层**，不替换现有字段，不改写 `importance`。

## 1. 输入：标准化事件（兼容现有 daily item）

```json
{
  "event_id": "e0d6fc4abd",
  "title": "...",
  "title_zh": "可选中文标题",
  "summary": "中文或原文摘要",
  "summary_zh": "可选中文摘要",
  "source_type": "fda | clinicaltrials | news | sec | hkex | cninfo | pubmed | other",
  "source_url": "https://...",
  "published_at": "2026-12-18",
  "first_seen_at": "可选 ISO 时间",
  "kind": "现有 daily kind：merger|licensing|approval|clinical|regulatory|clearance|trial|other",
  "importance": 2,
  "company_names": ["可选结构化企业名"],
  "company_roles": {"philips": "manufacturer"},
  "product_names": ["可选产品名"],
  "repeat_of": "可选；重复来源事件 id"
}
```

工程侧接入：现有 daily item 直接映射 `title/summary/source_url/published_* /kind/importance/entity/sponsor`；`entity/sponsor` 只在有结构化角色时进入 `company_names`/`company_roles`，不要把整段说明文字当企业名。

## 2. 输出：个性化事件（`PersonalizationEngine.personalize()` / `feed()`）

| 字段 | 类型 | 说明 |
|---|---|---|
| `event_id`, `dedupe_key` | string | 事件唯一 ID；feed 按它跨日去重 |
| `source_type`, `source_url`, `published_at`, `first_seen_at` | string | 原始来源与时间，保留证据 |
| `company_ids` | string[] | **直接企业角色**（申请方/制造商/监管主体/专利申请人/试验申办方/事件主体）的标准 ID；提及不算 |
| `company_match_types` | object | `{company_id: direct|mentioned_only}`；直接角色才进入 `company_ids` |
| `company_matches` | object[] | 每个匹配含 `matched_alias/role/basis/confidence`，供前端解释 |
| `product_ids`, `product_matches` | string[] / object[] | 旗舰产品主表命中；带 matched_alias 与 provenance |
| `product_codes`, `product_family_ids`, `product_family_matches` | string[] / arrays | 复用现有 product_families/product_catalog_zh 解析结构化产品码；带 family_id/family_name_zh/catalog_name_zh/provenance；未提供产品码时为空 |
| `domain_ids`, `explicit_domain_ids`, `inferred_domain_ids`, `domain_matches` | arrays | 领域与子方向；`domain_matches.provenance` 区分 `explicit` 与 `inferred_from_company` |
| `technology_ids`, `technology_matches` | arrays | 跨产品技术标签；带匹配词与 provenance |
| `event_type_ids`, `event_type_confidence`, `event_type_evidence` | array/float/string | 标准化事件类型（主类型在数组首位）与证据 |
| `evidence_quality` | object | `{level: high|medium|low, reason}`；不改变事实，只描述来源 |
| `industry_importance` | object | `{score: 1..5|null, source: existing_daily_importance|unavailable, unchanged:true}`；**永远不修改原始 importance** |
| `personal_relevance` | object | `{score:0..100, components:[匹配规则], minimum:15, is_probability:false}` |
| `personal_priority` | object | `{level: must_follow|prioritize|normal|not_interested, rank:4/3/2/0, reason}` |
| `matched_rules` | object[] | 每条规则 `rule_id/rule_type/matched_value/weight/explanation_zh` |
| `recommendation_reasons_zh` | string[] | 只基于真实匹配生成；没有匹配不输出泛泛理由 |
| `discovery_reasons_zh` | string[] | 仅发现候选的命中原因；未关注企业单独说明 |
| `classification_confidence`, `classification_version` | float/string | 规则置信度与目录指纹版本 |
| `facts`, `analysis`, `unknowns` | object[]/string[] | 原文事实、系统分析、仍待核实项分离 |
| `is_personal`, `is_discovery`, `filtered_out_reason`, `personal_excluded_reason`, `hard_filtered` | bool/string | 个人/发现/过滤状态；`hard_filtered=true` 为不感兴趣/屏蔽词，硬排除 |
| `global_safety_reason_zh` | string(optional) | 独立全局安全提示原因；不伪装个人命中 |

## 2.1 profile 校验模块（新增，可直接调用）

- `normalize_profile(profile, catalogs)`：校验未知企业/领域/技术/产品/事件类型/岗位 ID，重复去重，事件偏好仅允许 `must_follow|prioritize|normal|not_interested`；未知 ID 抛 `ProfileError`，避免拼写错误扩大订阅范围。
- `default_profile(role_id, catalogs)`：只设岗位，其余用户显式字段为空；岗位默认值由引擎按模板处理。
- `role_defaults(role_id, catalogs)`：供前端展示岗位默认建议。
- `merge_profile(base, overrides, catalogs)`：显式覆盖并重新校验。

## 2.2 profile 持久化参考实现（ProfileStore）

- `medradar.myradar.ProfileStore(path, catalogs)` 使用独立 SQLite 文件（与现有 `human.db` 分离），表：`my_radar_profile`、`my_radar_profile_audit`。
- 方法：`get(profile_id)`、`list()`、`save(profile, profile_id=None, actor='user', expected_revision=None)`、`delete(profile_id)`、`audit_trail(profile_id=None)`、`close()`。
- 保存前强制 `normalize_profile`，未知 ID 抛 `ProfileError`；`expected_revision` 防止并发覆盖。
- 工程 Agent 可直接使用该参考实现，或按同样表字段接入自己的 profile 存储；不修改现有 `HumanStore`。

## 2.3 端到端服务层（MyRadarService）

```python
from medradar.myradar import Catalogs, ProfileStore, MyRadarService

cats = Catalogs()
store = ProfileStore('data/my_radar.db', cats)
svc = MyRadarService(cats, store)
saved = svc.save_profile({'profile_id': 'u1', 'company_ids': ['philips'], 'keywords': ['血氧']})
feed = svc.feed('u1', daily_items)          # ProfileStore -> daily adapter -> build_feed
view = svc.frontend_view(feed)               # counts + personal/discovery/safety/platform_feed 分离
preview = svc.preview(profile_dict, daily_items)
```

- `profile not found` 默认抛 `ProfileError`；`allow_default=True` 时按空默认 profile 返回并标记 `profile_source=default`。
- 保存 profile 后可直接 feed；显式关闭 `personalization_enabled` 时返回 `platform_default`，`personal=[]`。
- 前端投影不混合 discovery 与 personal；`safety_alerts` 单独返回。

## 3. 用户画像输入（`profile`）

```json
{
  "profile_id": "user-001",
  "personalization_enabled": true,
  "strict_company": true,
  "company_ids": ["mindray", "philips", "masimo"],
  "priority_company_ids": ["philips"],
  "product_ids": ["farawave", "micra_av2"],
  "product_family_ids": ["mon_patient"],
  "domain_ids": ["patient_monitoring"],
  "priority_domain_ids": [],
  "technology_ids": ["medical_sensors", "dsp", "signal_quality"],
  "priority_technology_ids": [],
  "keywords": ["PPG", "血氧", "低灌注", "运动干扰"],
  "role_id": "algorithm_engineer",
  "event_type_preferences": {"product_recall": "must_follow", "financial_report": "not_interested", "fda_510k_clearance": "prioritize"},
  "not_interested_keywords": [],
  "discovery_enabled": true,
  "ignored_event_ids": []
}
```

规则优先级（从高到低）：**用户事件类型 `must_follow`/`not_interested` > 用户明确 `priority_company/domain/technology` > 事件类型 `prioritize` > 事件类型 `normal`（显式 normal 阻止岗位模板升级）> 岗位默认 `priority_event_types` > normal**。`not_interested` 与屏蔽关键词是硬排除，不进入个人或发现列表。

## 4. 计算与阈值（首版，可调整）

- 个人相关性（0–100，非概率）：直接企业 +45；关联企业 +25；产品 +35；明确领域 +15；推导领域 +5；明确技术 +10；关键词 +10；岗位默认仅在没有重复用户标签时 +5；事件类型 `must_follow` +20 / `prioritize` +15；`priority_company/domain/technology` 命中 +10。
- `is_personal` 需要至少一个**强命中**（直接/关联企业、产品、明确领域、技术、关键词、事件类型偏好）且 `score >= 15`；仅靠岗位默认和推导标签不产生个人情报。
- 严格企业：`strict_company=true` 且设置了 `company_ids` 时，必须命中关注企业或其时间有效的母/子公司（关联规则显示 `company_related`）；仅正文/标题提及（`mentioned_only`）不算。无匹配时允许真实零结果。
- 雷达发现：`discovery_enabled=true` 且未命中任何已关注企业、未硬过滤；命中关注领域/技术/关键词达到发现分数 10；发现列表与个人列表、严格企业筛选完全分离。
- 去重：`dedupe_events` 按 `event_id`/`dedupe_key` 合并跨日重复；`feed.counts.duplicates_removed` 单独暴露。
- 全局安全：事件类型为 `product_recall`/`safety_alert` 且原始 `importance >= 4` 时进入 `safety_alerts`；带 `global_safety_reason_zh`，不伪造个人关注命中。
- 关闭个性化：`personalization_enabled=false` 时 `mode=platform_default`，`personal=[]`、`discovery=[]`，返回去重后的 `platform_feed`（按原始 importance 排序），并可继续保留全局安全提示。

## 5. 事件类型与来源边界

- 510(k) 与 PMA、De Novo 分开；专利公开与授权分开；临床试验状态变化不默认当作结果；不良事件报告不写成已证实缺陷；MAUDE/MDR 保留报告级口径。
- `kind` 与 `source_type` 原样保留在 `facts`/返回字段中；标准事件类型只是系统分析层，`analysis` 中标注证据与置信度；低置信度时含 `low_confidence_candidate`。
- 原文未出现、由企业主营业务推导的标签标记 `inferred_from_company`，不写成原文事实。

## 5.1 现有 daily item 适配器（ROLE02 直接调用）

```python
from medradar.myradar import daily_item_to_event, daily_items_to_events, build_daily_feed

# 单条现有 daily item -> 标准事件
event = daily_item_to_event(daily_item)
# 整个每日 feed（profile 必须先 normalize_profile 校验）
feed = build_daily_feed(daily_items, normalized_profile, catalogs)
```

- 保留现有 `title/summary/url/source/kind/importance/entity/sponsor` 的事实；`entity` 的说明性后缀（`——...`）自动去掉；`DUNS` 保留为未解析实体，不伪造公司。
- 支持 `product_codes` / `product_code` / `device_product_code` 透传，交由 `product_families.json` 解析；无产品码时输出空列表。
- `source_type` 由现有 `source` 或 URL 域保守推断；`summary` 既可传中文也可传原文，不自动翻译。
- 已按生产 `/srv/medradar/data/radar/daily/2026-12-19.json` 实际字段对齐：优先使用 `company` 作为企业名；透传 `product_code`、`sources`、`source_kind`、`repeat_of`、`entity_context`、`product_code_context`、`analysis`、`unknown`；原 daily 的 `analysis`/`unknown` 作为事实层保留，`original_unknown` 追加到 `unknowns`，不冒充系统新推断。

## 6. 真实样例（生产 2026-12-18 鱼跃医疗血氧仪公告，s1 profile）

```json
{
  "event_id": "e0d6fc4abd",
  "source_type": "cninfo",
  "source_url": "http://static.cninfo.com.cn/finalpage/2026-12-15/1225724010.PDF",
  "published_at": "2026-12-18",
  "company_ids": [],
  "domain_ids": [
    "patient_monitoring"
  ],
  "technology_ids": [],
  "event_type_ids": [
    "regulatory_change_other"
  ],
  "evidence_quality": {
    "level": "high",
    "reason": "official regulatory/clinical/registry or publisher source URL"
  },
  "industry_importance": {
    "score": 2,
    "source": "existing_daily_importance",
    "unchanged": true
  },
  "personal_relevance": {
    "score": 25,
    "components": [
      {
        "rule_id": "domain:patient_monitoring",
        "rule_type": "domain_explicit",
        "matched_value": "patient_monitoring",
        "weight": 15,
        "explanation_zh": "命中你关注的技术领域：患者监护（原文出现“脉搏血氧”）。"
      },
      {
        "rule_id": "keyword:血氧",
        "rule_type": "keyword",
        "matched_value": "血氧",
        "weight": 10,
        "explanation_zh": "命中你的关键词：血氧。"
      }
    ],
    "minimum": 15,
    "is_probability": false
  },
  "personal_priority": {
    "level": "normal",
    "rank": 2,
    "reason": "默认正常展示"
  },
  "matched_rules": [
    {
      "rule_id": "domain:patient_monitoring",
      "rule_type": "domain_explicit",
      "matched_value": "patient_monitoring",
      "weight": 15,
      "explanation_zh": "命中你关注的技术领域：患者监护（原文出现“脉搏血氧”）。"
    },
    {
      "rule_id": "keyword:血氧",
      "rule_type": "keyword",
      "matched_value": "血氧",
      "weight": 10,
      "explanation_zh": "命中你的关键词：血氧。"
    }
  ],
  "recommendation_reasons_zh": [
    "命中你关注的技术领域：患者监护。",
    "原文命中你的关键词：血氧。"
  ],
  "discovery_reasons_zh": [],
  "classification_confidence": 0.68,
  "classification_version": "my-radar-001a.v1:05184708f210",
  "facts": [
    {
      "field": "title",
      "value": "鱼跃医疗（002223）：关于指环式脉搏血氧仪取得医疗器械注册证的公告",
      "source": "input title"
    },
    {
      "field": "source_url",
      "value": "http://static.cninfo.com.cn/finalpage/2026-12-15/1225724010.PDF"
    },
    {
      "field": "published_at",
      "value": "2026-12-18"
    },
    {
      "field": "industry_importance_raw",
      "value": 2
    }
  ],
  "analysis": [
    {
      "type": "event_type",
      "value": "regulatory_change_other",
      "evidence": "existing kind fallback: approval",
      "provenance": "low_confidence_candidate"
    }
  ],
  "unknowns": [
    "未识别到结构化企业角色；不能将正文提及视为企业正式成果"
  ],
  "is_personal": true,
  "is_discovery": false
}
```

## 7. 工程对接建议（不修改共享渲染文件的前提下）

1. 在用户设置/偏好存储中保存上面的 `profile`（建议扩展现有 `HumanStore.watchlist` 或新增 profile 表；保留既有 watchlist 兼容）。
2. 日情报 feed 在渲染前调用 `PersonalizationEngine.feed(events, profile)`；个人列表、发现列表、全局安全入口分开渲染；保留现有 `importance`、`kind`、`source_url`。
3. 用户可在界面调整岗位模板默认值；显式事件类型偏好必须覆盖岗位模板；提供 `personalization_enabled` 开关恢复平台原始 feed。
4. 前端展示 `recommendation_reasons_zh`、`matched_rules`、`facts/analysis/unknowns` 与 `classification_confidence`；不得把 `personal_relevance.score` 展示为概率。
5. 需要工程侧补的接口：profile CRUD、事件 feed 参数接收 profile、发现列表与全局安全入口；MY-RADAR 纯逻辑目录与契约由本 PR 提供。

## 第 37 轮补充：`safety_alerts` 口径

- 含 `product_recall` / `safety_alert` / `adverse_event_signal` 且原始行业 importance ≥4 的事件进入 `safety_alerts`，均标记 `global_safety=true`、`global_safety_reason_zh`。
- 全局安全独立于 personal/discovery 的硬过滤（包括 `not_interested`、屏蔽词、`ignored_event_ids`）；001B 平台安全提醒通道展示所有安全标签（不限 importance），口径更宽；两者的条数不能直接等同。
