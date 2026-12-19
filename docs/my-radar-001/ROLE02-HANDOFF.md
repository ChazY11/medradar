# MY-RADAR-001A · ROLE 02 / ROLE 03 交接说明

> 本 PR 只新增纯逻辑与受控配置，不修改现有 `daily.py`、`front.py`、`human.py` 或生产部署；工程 Agent 可直接消费模块与契约。

## 文件清单

- `config/my_radar/companies.json`：27 家 curated canonical 企业、别名、品牌、母子公司/收购有效时间与来源（已补充生产 daily 高频商业企业）；`Catalogs` 自动只读合并现有 `config/companies_device.json`（51 家、178 别名），去重后 109 家 canonical 企业（Covidien 等仍保持独立实体与时间边界）。
- `config/my_radar/domains.json`：20 个一级研发领域 + 93 个子方向。
- `config/my_radar/technologies.json`：26 个跨产品技术方向；`short_token_rules` 记录 AI/RF/CT/US/EP 等缩写上下文规则。
- `config/my_radar/event_types.json`：31 个标准事件类型及 510k/PMA/专利/试验/不良事件消歧规则。
- `config/my_radar/role_templates.json`：15 个岗位默认模板（可被用户显式设置覆盖）。
- `config/my_radar/products.json`：10 个旗舰产品别名映射（首版）。
- `medradar/myradar/`：`Catalogs` 加载器、`classify_event()`、`personalize_event()`、`build_feed()`、`dedupe_events()`、`PersonalizationEngine`、`profile.py`（normalize/default/role_defaults/merge；未知 ID fail-closed）、`daily_adapter.py`（daily item→标准事件/`build_daily_feed`）。
- `tests/test_my_radar_personalization.py`：12 项规则/场景/边界测试。
- `tools/my_radar_evaluate.py`：真实样本只读评估脚本。
- `docs/my-radar-001/BASELINE.md`、`DATA-CONTRACT-v1.md`、`EVALUATION.md`。

## 现有 daily 接入（第 19 轮）

- 直接调用 `daily_item_to_event(item)` 或 `build_daily_feed(items, normalized_profile, catalogs)`；无需改现有 daily JSON 生成逻辑。
- profile 新增 `product_family_ids`，事件带 `product_codes` 时可按产品家族命中（复用 204 个产品家族、7097 个产品码）。
- 适配器不会补造企业/产品：DUNS 保留为未解析实体，`entity` 的 `——...` 说明文字会被去掉，`product_codes` 缺失时为空。
- 已按生产 daily JSON 实际字段对齐：`company` 优先于 `entity_name`；`product_code`、`sources`、`source_kind`、`repeat_of`、`entity_context`、`product_code_context`、`analysis`、`unknown` 全部透传/保留。

## 产品与 profile 对接

- 复用现有 `config/product_families.json`（204 家族、7097 产品码）与 `product_catalog_zh.json`（2740 个产品码中文名）；事件若带 `product_codes`/`product_code`/`device_product_code`，自动输出 `product_codes`、`product_family_ids`、`product_family_matches`。
- 工程保存 profile 前调用 `normalize_profile()`，未知 ID 返回 `ProfileError`（类似现有 watchlist 拼写保护），不要静默扩大为全量 feed。
- 岗位模板用 `role_defaults()` 展示默认建议；用户显式事件偏好覆盖模板。

## profile 持久化参考（第 20 轮）

- 可直接实例化 `ProfileStore(path, catalogs)`；保存/更新强制校验与 revision 冲突保护；独立 SQLite 表不触碰 `human.db`。
- 若工程侧采用自己的用户偏好存储，至少保留本契约的字段与校验语义；用户显式设置优先于岗位模板。

## 端到端服务参考（第 21 轮）

- 直接实例化 `MyRadarService(catalogs, store)`：`save_profile` / `get_profile` / `feed` / `preview` / `frontend_view`。
- `feed(profile_id, daily_items)` 已串通 ProfileStore→daily_adapter→PersonalizationEngine；缺少 profile 时默认 `ProfileError`，显式 `allow_default=True` 才用默认 profile。
- `frontend_view(feed)` 输出 `mode/counts/personal/discovery/safety_alerts/platform_feed/classification_version`，各列表分离。

## 与已上线 001B 页面兼容（第 25 轮）

- 工程侧已有 `/daily` 的 My Radar 001B（localStorage key `medradar.myradar.v1`，schema_version 1，21 企业/11 域/17 事件/6 模板）。
- 新增 `compat_001b.py`：`prefs_001b_to_profile` / `profile_to_prefs_001b` 双向映射；未映射 ID 返回 warnings；建议先影子对比，不直接覆盖 localStorage。
- 详细差异与语义风险见 `CONTRACT-ALIGNMENT-001B.md`。

## 001B 企业目录扩充（第 27 轮）

- 已新增 `medradar/radar/my_radar_companies.py` 并在 `my_radar.py` 中 `COMPANY_CATALOG.extend(EXTRA_COMPANY_CATALOG)`；保留原 21 IDs，共 109 家。
- 001B 原测试 6 项 + 新增回归 1 项 = 7 项通过；未改 `daily.py`、`my_radar_assets.py`、localStorage/prefs schema。
- 合并后由 ROLE03 部署并在真实页面复核企业选择器/推荐结果。

## 001B 技术域扩充（第 28 轮）

- 已新增 `medradar/radar/my_radar_domains.py` 并在 `my_radar.py` 中 `TECH_DOMAINS.extend(EXTRA_TECH_DOMAINS)`；原 11 域 ID 保持不变，总 19 域。
- 001B 测试 8 项通过；未改 UI/localStorage/prefs schema。覆盖提升来自更宽词表，不等于精度；需真实页面抽检与人工校准。
- 合并后由 ROLE03 部署并复核。

## 001B 试验分类修复（第 29 轮）

- 工程侧 #1543 已把 001B 升级为 31 类 canonical 事件；#1546 修结果误标；本轮补 `CANON_ORDER`：`clinical_trial_status_change` 优先于 `clinical_trial_started`。
- 真实 622 行：`clinical_trial_status_change` 1→2、`clinical_trial_started` 112→111；结果保持 10；001B 测试 12 项通过。
- 未改 UI/localStorage/prefs schema；待 ROLE03 部署回归。

## 001B 最新 canonical 兼容（第 30 轮）

- `compat_001b.py` 已跟进 001B 最新结构：企业 109、域 19、事件 31 canonical、模板 20；旧版 17 类事件/6 模板 prefs 仍可读。
- 新子技术（`domain__subtech`）无法精确映射到 001A 技术时回退到父域并 warning；不伪造技术 ID。
- 001A 测试 27 项通过；未改 UI/localStorage/prefs schema。

## 第 31 轮：ignored_event_ids 支持

- profile 新增 `ignored_event_ids`；单条忽略只排除个人/发现，不隐藏全局重大安全提示（独立计算）。
- 001B prefs↔profile 双向保留 ignored_event_ids；001A 测试 28 项通过。

## 生产只读验证（第 32 轮）

- 生产 `/daily/2026-12-19` 已见 My Radar：128 企业（109 curated + 19 daily 实体）、19 域、31 事件、20 模板；Chrome headless 初始化成功。
- 详细证据与验证边界见 `PRODUCTION-VERIFY.md`；未做生产写入。

## 生产 E2E 与 default_view 修复（第 33 轮）

- 0001B 设置保存逻辑在 `savePrefs()` 前补 `prefs.default_view='my'`，修复刷新后回退全部视图；001B 测试 13 项通过。
- 生产 CDP 验证其余路径正常；详情见 `PRODUCTION-VERIFY.md` 第 5 节；待 ROLE03 部署验证修复。

## 第 34 轮：中国注册证分类

- 001A 区分“取得/获得注册证”(`regulatory_clearance_other`) 与“变更/延续注册”(`regulatory_change_other`)；生产唯一事件 `regulatory_clearance_other` 3→11、`regulatory_change_other` 24→16；001A 测试 29 项通过。
- 未改 001B；生产 default_view 修复仍待 ROLE03 部署。

## 第 35 轮：100 条审计 v2

- 8 类误判修复；001A 企业主表增至 110 家（新增鱼跃/补 Edwards alias）；001A 测试 30 项、001B 测试 16 项通过；001B 域词同步收紧。
- 生产尚未部署本轮及 default_view 修复；详见 `AUDIT-100-v2.md`。

## 第 36 轮：部署后复测

- 生产 CDP 复测 default_view 修复生效：保存后刷新仍停留在“我的情报”，localStorage 偏好保留；发现 3 条，全部 50 条，无错误。
- 001B 企业目录已同步 yuwell（鱼跃医疗），001B 测试 17 项通过；生产部署前 curated 仍显示 109。

## 第 37 轮：安全通道口径

- 001B 平台安全提醒：三类安全标签全量展示（不限 importance，15天样本112行/622行）；001A safety_alerts：三类且 importance≥4（19唯一事件/256）；两者均独立于个人过滤。
- 001A 已纳入高重要性 adverse_event_signal；001A 测试 31 项通过。若要统一页面与后端条数，需产品侧选择阈值口径。

## 第 38 轮：001B 产品家族 payload

- 001B 服务端 item 新增 product_codes/product_family_ids/product_family_matches；复用 config/product_families.json 与 product_catalog_zh.json；未带产品码的行保持空。
- 生产 622 行：164 行带码、163 行解析家族（26.2% 行覆盖）；001B 测试 19 项通过；UI 未改，待工程接入。

## 第 39 轮：企业别名最高置信度

- `_company_matches` 同一企业保留最高置信度匹配；繁简/多别名不再因首命中正文而锁为 mentioned_only；微創醫療等恢复 direct 命中。
- 生产样本企业直接 29.30%→31.64%（唯一事件）、45.82%→51.45%（行级）；001A 测试 32 项通过。

## 第 40 轮：结构化企业名匹配

- `_company_matches` 纳入结构化 `company_names`；Essilor/TENDFO/B.Braun 等直接命中修复；B.Braun 变体别名同步 001A/001B。
- 企业直接 33.98%（唯一事件）/53.22%（行级）；001A 测试 33 项、001B 测试 22 项通过。

## 第 41 轮：企业主表扩充

- 新增 44 家生产高频商业企业，001A curated 121/合并 154；001B 目录 154；企业直接 51.17%（唯一）/62.22%（行级）；001A 测试 34、001B 测试 23 通过。

## 第 42 轮：001B NMPA 分类同步

- 001B `classify_event` 新增 REG_CHANGE_RE，注册证变更/延续归 regulatory_change_other，不再被 clearance_other 抢先；生产 622 行 clearance_other 48→42、change_other 36→42；001B 测试 25 项通过。

## 第 43 轮：生产最新状态

- 生产 `/daily/2026-12-19`：162 企业（154 curated + 8 daily）、19 域、31 事件、20 模板；产品家族 UI 已上线并显示 HAW→神经调控与神经外科；当日 16 条带产品码、1 条未细分；default_view 修复生效。
- 服务端 NMPA 修复#1588仍需接口/抽样确认；未写生产数据。

## 第 44 轮：NMPA 修复生产确认

- `/daily/2026-12-10` 历史页 payload：阳普医疗延续注册→regulatory_change_other；九强/凯普/透景/普门取得注册证→regulatory_clearance_other；#1588 已部署。
- 历史页企业 165 = 154 curated + 11 daily；仅只读验证，未写生产数据。

## 第 45 轮：001B 辅助标签收紧

- MNA_RE/FINANCIAL_RE 不再因“合并范围”“未披露对业绩的影响”误加 acquisition/financial_report；真实并购/财务措辞仍命中；001B 测试 27 项通过。

## 工程接口建议（首版）

1. `PersonalizationEngine.feed(events, profile)` 返回 `{schema, mode, personal, discovery, safety_alerts, platform_feed, excluded, counts, classification_version}`。
2. `personal`、`discovery`、`safety_alerts` 分开渲染；严格企业筛选只作用于 `personal`，`discovery` 不污染企业筛选结果；`safety_alerts` 不伪装成个人命中。
3. 用户设置保存 `profile`（company_ids/domain_ids/technology_ids/keywords/role_id/event_type_preferences/strict_company/discovery_enabled/personalization_enabled）；岗位于模板只作默认值，用户显式事件偏好优先。
4. 前端展示 `recommendation_reasons_zh`、`matched_rules`、`discovery_reasons_zh`、`facts/analysis/unknowns`、`industry_importance`、`personal_relevance.score`（明确标注非概率）、`personal_priority`。
5. 复用现有 `human.db.watchlist` 的保存筛选能力时，可在白名单/接口层增加 profile 字段；不要破坏现有 `scope/source/topic/company/q/specialty` 语义。
6. 现有日情报 JSON 可先通过 `event_id/title/summary/published_at/source_url/kind/importance/entity/sponsor` 映射到标准化事件输入，再接入本模块。

## 与生产边界

- 未改生产站点、未部署；生产发布仍由 ROLE 03 执行。
- 工程侧接入后需要补充真实用户 UI 与保存接口；本轮交付逻辑与契约，不声称前端已上线。
