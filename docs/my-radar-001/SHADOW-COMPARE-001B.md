# MY-RADAR-001A / 001B 真实数据影子对比

> 目的：在工程侧 001B 已上线 `/daily` 的前提下，用同一批生产 daily JSON 比较 001B 与 001A 的元数据覆盖与 filter 结果，避免未经验证替换 UI。

## 1. 样本与口径

- 生产 daily JSON 只读副本：2026-12-05 至 2026-12-19，共 15 个文件、**622 行**、256 个唯一事件。
- 001B：读取 `medradar/radar/my_radar.py`，调用 `build_payload` 对每日 items 重新构建 metadata；filter 用 Python 复刻 001B 页面条件（My 视图：已选企业 AND 已选领域/技术 AND 已选关键词/产品全部命中；无已选偏好不筛选）。不是浏览器实测，排序/展示细节可能不同。
- 001A：`daily_item_to_event` → `classify_event`；场景 prefs 通过 `prefs_001b_to_profile` 转换后调用 `PersonalizationEngine.feed`。

## 2. 元数据覆盖（622 行）

| 指标 | 001B | 001A |
|---|---:|---:|
| 企业有任意 ID | **78.78%**（ curated 命中 + 当日公司/DUNS） | — |
| 企业 curated/直接 ID | 10.29% → **47.43%**（第27轮扩充001B企业目录后） | **44.37%** |
| 领域/技术域命中 | 35.53% → **46.62%**（第28轮扩充8域后） | 24.92%（explicit domain） |
| 技术标签命中 | 5.47% → **18.33%**（第28轮扩充8域后） | 6.43% |
| 事件分类 | 17 类用户事件 | 31 类标准事件（更细） |

### 事件类型分布（行级）

- 001B（第29轮修复后）：regulatory_approval 183、other_news 208、recall 82、merger 36、financing 36、safety_warning 19、adverse_signal 11、technology_change 10、strategic_partnership 10、trial_result 10、financial_news 6、standards 5、competitor_new_product 4、performance_change 1、new_product_model 1。
- 001A：fda_510k_clearance 139、regulatory_change_other 79、clinical_trial_status_change 127、product_recall 88、other 66、financial_report 33、financing 25、acquisition 21、fda_pma/clearance other 11、organization_people_change 10、partnership 7、paper_publication 5、guideline_update 4、clinical_trial_results 3、new_product_launch 3。
- 差异：001A 把 510(k)、PMA、De Novo、其他监管变化拆开；001B 把 trial / clinical 都归到 trial_result，把多数批准归到 regulatory_approval。两者服务目标不同（001A 可解释研发情报，001B 用户友好标签）。

## 3. prefs 场景对比（全部 15 天，001B 行级；001A 唯一事件级）

| 场景 | 001B 过滤行 | 001A personal 唯一 | 001A discovery 唯一 |
|---|---:|---:|---:|
| patient_monitor（Philips + 患者监护 + spo2 + 血氧 + recall/审批/新产品） | 0 | 0 | 1 |
| anesthesia（德尔格/GE/迈瑞 + 呼吸麻醉 + ventilator + 麻醉/呼吸机 + recall/安全/审批） | 0 | 2 | 0 |

### 关键发现

1. **001B 是严格 AND 过滤器**：只要选择了企业，就要求企业命中；同时还要命中领域/技术和关键词/产品。001A 是带最小强命中门槛的加权规则引擎，强企业信号可在关键词未同时命中时产生个人情报。两者对同一 prefs 的结果可能不同，这不是简单 bug，而是产品语义差异。
2. **企业覆盖**：001B 的 curated 覆盖 10.29%，其余依赖当日公司名/DUNS 作为动态实体（78.78% 任意识别）；001A 通过 109 家 canonical 主表+别名边界达到 44.37% 直接命中，更适合严格企业筛选和母子公司时间边界。
3. **领域词表**：001B 泛关键词匹配覆盖 35.53%，001A 受控 explicit domain 24.92% 更保守；001B 的用户可见召回更高，但需要后续人工核查误匹配。
4. **事件语义**：001A 对 510(k)/PMA、trial status/results、recall/safety 的区分更细，适合可解释研发判断；001B 的 17 类标签更简洁，适合当前页面。

## 4. 建议（不直接替换）

- 短期：保留 001B 页面交互与 localStorage prefs；将 001A 作为**影子后端**，工程侧可把 001B prefs 经 `compat_001b.prefs_001b_to_profile` 转成 profile，比较个人/发现/理由差异后再切换。
- 中期：优先把 001A 的 109 家企业主表与细分事件类型用于 001B 的服务端元数据（需工程侧排期与回归；不直接改变 001B UI）；对 001B 的 `selected_products`、`ignored_event_ids` 补齐 schema。
- 质量：对 001B 的 35.53% domain coverage 与 001A 的 explicit 24.92% 做人工抽检，避免把泛关键词误匹配带入推荐。

## 5. 复跑

```bash
PYTHONPATH=. python tools/my_radar_shadow_compare.py <production-json-dir> --out shadow.json
```

工具在本地复刻 001B 页面 filter 语义用于方向性对比；不可替代浏览器 E2E 验证。


## 第 27 轮更新：001B 服务端企业目录扩充（additive）

- 新增 `medradar/radar/my_radar_companies.py`：从 001A canonical 企业主表补充 88 家到 001B `COMPANY_CATALOG`（原 21 个 ID 和字段保持不变，共 109 家）。
- 为 001B 的简单子串匹配过滤了“强生/微创”等会在其他中文名内部误命中的短别名；英文别名长度≤3 不加入；新增回归断言九强生物不会误命中强生、微创手术不会误命中 MicroPort。
- 在同一 15 天/622 行生产样本上：001B curated 企业覆盖由 **10.29% 提升至 47.43%**（company_any 仍为 78.78%）；001A item-level 直接覆盖仍为 44.37%（口径略有差异：001B 为子串匹配，001A 为边界+时间关系匹配）。
- 001B 原有测试 6 项 + 新增 1 项 = **7 项通过**；001A 测试 26 项通过。
- 仅改服务端企业目录与测试，不改 001B 页面/JS/localStorage/prefs schema；仍需工程侧部署和浏览器回归。

## 第 28 轮更新：001B 服务端技术域扩充（additive）

- 新增 `medradar/radar/my_radar_domains.py`：从 001A 技术域扩展 8 个 001B 缺失域（medical_imaging、endoscopy_minimally_invasive、surgical_robotics、infusion_life_support、emergency_defibrillation、medical_software_ai、rehabilitation_home、materials_implants），共 25 个子技术；原 11 个域与 13 个子技术 ID 保持不变，总域数 **19**。
- 同一 15 天/622 行生产样本：001B domain_any **35.53% → 46.62%**；tech_any **5.47% → 18.33%**。001A 口径未变（explicit domain 24.92%、tech 6.43%）。
- 覆盖提升不等于精度提升：001B 对中文关键词仍是子串匹配，且扩展词表包含 broader 关键词（AI/算法/材料/影像等）；需要页面抽检与后续人工核查。已剔除 `us` 等高风险短词。
- 001B 测试：原有 6 项 + 第27轮企业 1 项 + 第28轮技术域 1 项 = **8 项通过**；001A 测试 26 项通过。
- 仅改服务端目录与测试，不改 `daily.py`、`my_radar_assets.py`、localStorage/prefs schema；待 ROLE03 部署并做浏览器回归。

## 第 29 轮更新：新增域命中抽检 + 001B 试验分类修复

### 新增 8 域真实命中抽检（15 天生产 daily JSON，行级，含跨日重复）

| 新增域 | 命中行 | 代表样本 / 说明 |
|---|---:|---|
| medical_imaging | 7 | A2z Radiology AI 510(k)、MRI 研究；GE HealthCare 人事新闻因摘要含“磁共振”命中 |
| endoscopy_minimally_invasive | 14 | 内镜减重、结肠镜 AI、Olympus 胃镜召回、KARL STORZ 视频内镜 |
| surgical_robotics | 27 | J&J Monarch、MicroPort TiRobot、Blue Belt CORI、手术机器人新闻 |
| infusion_life_support | 12 | B.Braun Infusomat、胰岛素泵安全警示；IABP 因摘要含“生命支持”命中 |
| emergency_defibrillation | 3 | COMPACT BVM 复苏器（摘要含“急救”） |
| medical_software_ai | 44 | RSNA AI 放射报告、网络安全、软件类 510(k) |
| rehabilitation_home | 16 | 步态康复、外骨骼、睡眠监测；Shockwave 因摘要“康复”命中 |
| materials_implants | 28 | 植入式 CGM、IOL、骨科植入物、可降解材料 |

抽检结论：命中都能追溯到原文关键词，暂未发现必须删除的确定性硬错误；但 001B 的域标签是**粗粒度主题标签**，如 IABP/BVM 被“生命支持/急救”归入相关域，不能当作精确产品分类；后续仍应人工抽检。

### 001B 事件分类修复：试验登记不再被误标为“出现临床试验结果”

- 修复前：`kind in ('trial','clinical')` 或 NCT/试验关键词一律打 `trial_result`，导致 129/622 行被标为“出现临床试验结果”。
- 修复后：
  - 仅当文本含明确结果信号（results/结果/primary endpoint met/达到主要终点/topline/readout 等）时打 `trial_result`；
  - 无结果信号的 trial/clinical 记录主类型归 `other_news`，同时保留技术/性能等辅助标签用于筛选；
  - 抑制“技术/设计/算法/材料”泛词把无结果试验记录抢成 `technology_change`。
- 真实样本行级变化：`trial_result` **129 → 10**；`other_news` **89 → 208**；`technology_change` 10（未被泛词抬高），`performance_change` 1、`new_product_model` 1。
- 001B 测试：新增试验登记/结果/召回回归测试，合计 **10 项全部通过**；001A 测试 26 项通过。
- 未改 UI、localStorage、prefs schema；待 ROLE03 部署并做浏览器回归。
