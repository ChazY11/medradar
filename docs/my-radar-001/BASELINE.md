# MY-RADAR-001A · 现有系统基线调查

> 日期：2026-12-19。工作范围：main（调查时最新提交见下）+ 生产 https://medradar.icu 的公开只读页面。未改生产站点、未写入生产数据库。

## 1. 系统现状（代码与生产入口）

- 生产 `/daily` 与 `/daily/<date>` 页面可用；每日情报由 `medradar/radar/daily.py` 渲染，数据路径为 `data/radar/daily/<date>.json`（生产运行环境持有，仓库中没有这些数据 JSON）。
- 当前每日情报只有 3 个本地筛选视图：`全部`、`只看重要`（页面 data-imp 与阈值 `_IMPORTANT_AT`，当前阈值 4）、`只看今天新的`（`data-fresh` / `repeat_of`）。
- 当前 `daily.py` 把重要性作为 1–5 分的模型字段显示；`data-imp` 缺失时页面值可能为 0（未打分）。行业重要性排序规则由 `KIND_ORDER` 与模型 importance 共同驱动；页面没有独立的个人相关性/个人优先级字段。
- `medradar/radar/front.py` 首页只用既有 `importance` 和事件类型做排序/编排；没有用户画像参数。
- `medradar/radar/human.py` 已有独立 `HumanStore` SQLite 侧库和 `watchlist` 表，`_clean_filter` 当前白名单：`scope, source, topic, company, record_type, confirmation, change_state, published_from/to, observed_from/to, min_confidence, q, order, specialty`；`specialty` 只接受 `medradar/radar/specialties.py` 的已注册方向。它是可复用的保存筛选基础设施，但不能表达 MY-RADAR 的岗位、技术标签、事件偏好与个人优先级。
- 现有企业归一化：`config/companies_device.json`（parent→subsidiary aliases；本调查时点约 13.8KB）；`medradar/radar/aliases.py` 只是中文搜索便利表；`company_identity.py` 只做 FDA 法律名 OCR 保守解析。没有统一覆盖多来源公司角色、有效时间范围和置信度的 MY-RADAR 企业实体体系。
- 当前每日情报公开结构有 `title/title_zh`、`summary`、`kind`（8类）、`importance`、`source_url`、`entity/sponsor` 等字段；没有标准化的 `product_ids`、`domain_ids`、`technology_ids`、独立个人相关性字段或可解释推荐规则输出。
- 现有事件大类（daily.py）：`merger, licensing, approval, clinical, regulatory, clearance, trial, other`；没有区分 510(k)/PMA/De Novo、专利公开/授权、试验状态变化/试验结果等细粒度事件类型。
- 现有来源覆盖：FDA（accessdata / openFDA 类）、ClinicalTrials.gov、SEC、HKEX、cninfo、MedTech Dive、gov.uk 等；来源通过 `source_url` 与 `entity/sponsor` 关联，企业/产品没有跨源统一 ID。

## 2. 真实只读样本基线（生产 `/daily/<date>` 公开页面）

- 抽样日期：2026-12-13、12-14、12-15、12-16、12-17、12-18、12-19（连续 7 天，含所有可公开渲染的 daily-item）。
- 分母：7 天页面共 **323 行情报**；按 `data-event id`（页面 `li id` 前 10 位）去重后 **155 个唯一事件**。
- 每日行数：12-19=50、12-18=50、12-17=47、12-16=44、12-15=45、12-14=43、12-13=44。
- 重复：**168 行重复出现**，重复行占比 **168/323 = 52.01%**；跨日重复是当前页面显著现象。
- 重要性分布（行级，data-imp）：0=20、1=32、2=117、3=95、4=54、5=5；其中 0 代表未打分/缺失而非“低重要”。≥4 行数为 59/323=18.3%。
- 中文内容：中文摘要（含 CJK）**321/323=99.38%**；标题含 CJK **168/323=52.01%**（英文标题常见，中文摘要覆盖较高）。
- 现有事件大类（行级）：监管变化 87、器械清关 75、其他 62、临床试验 57、临床与科研 17、并购与交易 16、审批与批准 9。
- 页面字段：`关联档案/entity` 非空 **261/323=80.80%**；但其中包含大量大学、医院、DUNS、说明性文字（例如 “——这家公司不在美国 UDI 器械注册表里…”），不是可直接用于企业筛选的结构化公司名。
- 来源域名（行级）：accessdata.fda.gov 112、clinicaltrials.gov 70、medtechdive.com 70、hk1.hkexnews/… 20、gov.uk 15、sec.gov 13、fda.gov 12、cninfo 11。

## 2.1 生产 daily JSON 字段抽查（只读，2026-12-19）

- `/srv/medradar/data/radar/daily/2026-12-19.json` 有 51 个 item；字段包含 `kind/source/url/title/company/published_raw/identifier/event_id/entity_name/entity_duns/sources/analysis/unknown/summary/importance/source_kind/repeat_of/entity_context/product_code` 等。
- 当天 51 条中 `company` 41 条、`product_code` 16 条、`entity_name` 字段存在但大量为空；`entities`/`companies`/`product_codes`/`company_roles` 字段不存在（需要从 `company`/`product_code` 映射）。
- 因此 daily_adapter 优先用 `company`（而非空的 `entity_name`），透传 `product_code` 与 `sources/analysis/unknown/entity_context/product_code_context/repeat_of/source_kind`；未把原始 `analysis` 当作新事实，保留到 `original_analysis` 与 `unknowns`。

## 3. MY-RADAR 原型在样本上的首版覆盖（可重复评估，非现有生产字段）

- 样本、规则版本与评估脚本：`tools/my_radar_evaluate.py`；输出见 `EVALUATION.md`。
- 去重后 155 个唯一事件：企业直接命中 **9.68%**（15/155）、任意企业匹配 **10.97%**、领域原文明确命中 **32.9%**、领域含推导命中 **40.0%**、技术原文明确命中 **8.39%**、标准事件类型非 `other` **94.19%**、产品原文明确命中 **0%**。
- 说明：公司主表已扩充为 73 家 curated canonical 企业（新增生产 daily 高频商业企业），并在 Catalogs 加载时自动合并现有 `config/companies_device.json`（51 家、178 别名），去重后共 109 家 canonical 企业；样本中大量实体为大学/医院/DUNS 或名录外企业，因此企业覆盖是首版保守值；产品 ID 需要后续接入产品注册表/型号解析后才能提高。

## 4. 初步发现（真实样本与代码）

1. `importance` 是行业重要性的单一模型分，不能直接当作个人相关性；页面“只看重要”只按 data-imp 阈值过滤，不能表达“我关注企业/技术/岗位”。
2. `repeat_of` 导致跨日重复行 52%；按 event_id 去重必须进入个性化 feed，不能重复计数为多条个人情报。
3. `entity/sponsor` 只是文本关联，可能包含学校、医院、DUNS 或说明性句子；企业匹配必须区分角色与证据来源，不能把正文/标题提及当成企业正式成果。
4. `kind` 只有 8 类，不能区分 510(k)/PMA/De Novo、专利公开/授权、试验记录更新/结果；必须新增标准化事件类型并保留原始 kind/source_type。
5. `watchlist` 是可复用的保存筛选表，但白名单没有岗位/技术/事件偏好/个人优先级；后续由工程 Agent 扩展接口和用户设置，MY-RADAR 纯逻辑模块提供计算与契约。
6. 当前没有跨源统一产品 ID/技术标签；首版以受控词典 + 证据来源标签（explicit/inferred/low_confidence）先落地，后续接入现有器械实体解析。

## 5. 未完成/边界

- 本研究为真实生产只读页面快照；未调用生产数据库，未修改生产数据。
- 7 天样本为 323 行（155 唯一）；尚未扩大到 30 天。
- 首版人工抽查聚焦错误案例（见 EVALUATION.md），尚未完成 100 条逐条双人标注，准确率不虚报。
