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
| 领域/技术域命中 | 35.53% → 46.62% → **45.82%**（第35轮收紧泛词后） | **21.54%**（explicit domain，第35轮修复后） |
| 技术标签命中 | 5.47% → 18.33% → **17.52%**（第35轮收紧泛词后） | **6.43%** |
| 事件分类 | 17 类用户事件 | 31 类标准事件（更细） |

### 事件类型分布（行级）

- 001B（最新 main canonical 31 类，含 #1546 + 第29轮 status 排序修复）：fda_510k_clearance 135、clinical_trial_started 111、product_recall 82、other 63、regulatory_clearance_other 48、acquisition 36、regulatory_change_other 36、financing 23、safety_alert 19、investment 12、adverse_event_signal 11、clinical_trial_results 10、clinical_trial_status_change 2、partnership 10、organization_people_change 10、financial_report 5、new_product_launch 4、guideline_update 3、new_technology_disclosure 2。
- 001A（第35轮修复后，622 行）：fda_510k_clearance 139、clinical_trial_status_change 130、product_recall 88、other 66、regulatory_change_other 49、financial_report 34、regulatory_clearance_other 32、financing 25、acquisition 20、organization_people_change 10、safety_alert 9、partnership 7、paper_publication 5、guideline_update 4、new_product_launch 3、manufacturing_change 1（001A 唯一事件口径见 AUDIT-100-v2.md）。
- 差异：工程侧 #1543 已把 001B 事件类型升级为 001A 的 31 类 canonical 事件（`my_radar_events.py`），事件 ID 基本对齐；剩余差异主要在 heuristic 命中阈值：001B 更宽松（clinical_trial_started 109、results 10），001A 更保守（clinical_trial_status_change 127、results 3）。两者事件语义已同构，覆盖差异不等于精度差异。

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



## 第 29 轮更新：新增域命中抽检 + canonical 事件分类收尾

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

抽检结论：命中都可追溯到原文关键词，暂未发现必须删除的确定性硬错误；001B 域标签是**粗粒度主题标签**（如 IABP/BVM 被“生命支持/急救”归入相关域），不能当作精确产品分类。

### canonical 事件分类收尾

- 工程侧 #1543 已把 001B 升级为 31 类 canonical 事件（`my_radar_events.py`）；#1546 已修复“观察性研究/登记记录误标结果”：去掉 RESULT_RE 裸 `outcome`，无结果 clinical 记录归 `other`。
- 真实 622 行变化（canonical 31 类后 → #1546）：`clinical_trial_results` **46 → 10**；`clinical_trial_started` **82 → 112**；`other` **55 → 63**。
- 本轮补修残留优先级：`CANON_ORDER` 将 `clinical_trial_status_change` 放到 `clinical_trial_started` 之前，使“暂停/终止/恢复”的试验记录主类型为状态变化而非启动。真实 622 行：`clinical_trial_status_change` **1 → 2**、`clinical_trial_started` **112 → 111**，其他不变。
- 001B 测试：**12 项通过**（11 个 #1546 后现有测试 + 新增 status/started 优先级测试）；001A 测试 26 项通过。
- 未改 UI、localStorage、prefs schema；待 ROLE03 部署并做浏览器回归。

## 第 34 轮更新：中国 NMPA 注册证获批 vs 变更/延续分类

- 真实生产 daily JSON（15 天/622 行/256 唯一事件）中，原先把大量中文“取得医疗器械注册证书”公告统一归 `regulatory_change_other`。
- 001A `_event_type` 新增规则（在 fallback 前）：
  - 取得/获得注册证、批准注册、注册证获批、医疗器械注册证书等 → `regulatory_clearance_other`；
  - 变更注册、延续注册、注册证变更/延续、注销/撤销注册 → `regulatory_change_other`。
- 真实唯一事件变化：`regulatory_clearance_other` **3 → 11**；`regulatory_change_other` **24 → 16**；其他事件类型不变（`fda_510k_clearance` 31、`clinical_trial_status_change` 97、`product_recall` 34 等）。
- 保留 `kind='approval'` 但无注册证措辞的 CMS 类事件仍归 `regulatory_change_other`（未扩大许可判定）。
- 001A 测试 **29 项通过**（新增 NMPA 获批/变更/延续回归）。
- 未改 001B UI/prefs；本轮为 001A 分类精度改进。

## 第 35 轮更新：100 条审计 v2 修复

- 从 256 个唯一事件固定种子抽 100 条逐条人工查看，发现 8 类明确误判（volumetric/三维/控制台/delivery system/SPAC 名称 Acquisition/Outcomes 标题/安全警告措辞/Edwards 与鱼跃别名缺失）。
- 001A 与 001B 同步收紧领域泛词（volumetric、三维、控制台、delivery system）；001A 调整并购与试验结果正则、安全警示规则、企业主表（新增鱼跃 110 家，补 Edwards alias）。
- 真实样本：001A 企业直接（行级）44.37%→**45.82%**；领域 explicit 24.92%→**21.54%**（收紧泛词）；技术 6.43% 不变；001B domain_any 46.62%→**45.82%**、tech_any 18.33%→**17.52%**。
- 001A 测试 **30 项通过**；001B 测试 **16 项通过**。详见 `AUDIT-100-v2.md`。

## 第 37 轮更新：安全通道口径对比

- 001B 平台安全提醒：所有 `product_recall/safety_alert/adverse_event_signal`，行级 112/622（15 天样本，含重复）；不限 importance；独立于 My/Discovery 个人过滤。
- 001A safety_alerts：三类事件且原始 importance≥4，唯一事件 19/256（召回18 + 安全警告1 + 高重要性不良事件0）；同样独立于个人硬过滤。
- 001A 第37轮新增纳入高重要性 `adverse_event_signal` 并加测试；001A 测试 31 项通过。
- 两者目的相同但阈值不同：001B 全量提示、001A 高严重度提示；页面条数差异属语义差异，不是 bug。

## 第 38 轮更新：001B 产品家族 payload 覆盖

- 001B 服务端 payload 新增 `product_codes / product_family_ids / product_family_matches`，复用产品家族与中文产品目录。
- 生产 622 行：带 product_code 164 行，解析到产品家族 163 行（编码行 99.4%，全部行 26.2%）；其余无 product_code 的行不推断。
- 001B 测试 19 项通过；UI 暂未消费新字段。

## 第 39 轮更新：企业别名最高置信度修复

- 001A `_company_matches` 不再首命中锁定同一 canonical 企业，改为保留最高置信度候选（结构化字段/title 优先于正文提及）；修复繁简别名导致 `mentioned_only` 错过直接企业匹配的问题。
- 生产样本：001A 企业直接命中（行级）**45.82% → 51.45%**；唯一事件 **29.30% → 31.64%**；001B curated 47.43% → 47.91%（含鱼跃同步后的目录）。
- 001A 测试 32 项通过。

## 第 40 轮更新：结构化 company_names 别名匹配

- 001A `_company_matches` 将结构化 `company_names` 纳入别名命中；Essilor International、Shanghai TENDFO、B.Braun Medical 等现在直接命中 canonical 企业；B.Braun 点号/空格变体别名同步到 001A/001B。
- 生产样本：001A 企业直接（行级）51.45%→**53.22%**，唯一事件 31.64%→**33.98%**，任意匹配 34.38%；001B curated 48.07%。
- 001A 测试 33 项、001B 测试 22 项通过。

## 第 41 轮更新：企业主表补齐 44 家商业公司

- 001A curated 121 / 合并 canonical 154；001B 目录 21+133=154。
- 生产 15 天 622 行：001A 企业直接 62.22%（行级）/ 唯一事件 51.17%；001B curated 57.07%（行级）；001A/001B 测试 34/23 项通过。
- 数量说明：企业覆盖大幅上升来自把生产 company 字段中的高频商业公司纳入 canonical；大学/医院/个人不纳入。

## 第 42 轮更新：001B NMPA 注册证分类

- 001B 修复“注册证变更/延续注册”被 clearance_other 抢先的问题；生产 622 行 clearance_other 48→42、change_other 36→42（6 行归位）。
- 001B 测试 25 项、001A 测试 34 项通过；两套体系 NMPA 获批/变更区分现已一致。

## 第 45 轮更新：001B 辅助标签精度

- 收紧 MNA_RE / FINANCIAL_RE：不再因“合并范围”“未披露对业绩的影响”产生错误 acquisition/financial_report 辅助标签；主事件类型不变。
- 001B 测试 27 项通过；真实并购/财务措辞回归保留。
