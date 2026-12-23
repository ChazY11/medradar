# Ethicon ECHELON 3000 电动腔镜切割吻合器

**英文正式名称**：Ethicon ECHELON 3000 Powered Endoscopic Linear Stapler  
**产品 ID**：`SURG-ECHELON3000-001`  
**研究状态**：首批研究完成；尚未接入生产网站、数据库或公共 PDF 流水线。

> 证据口径：A 为监管/注册一手资料，B 为论文或限定范围证据，C 为厂商页面/资料。厂商对比不等于独立临床优效；MAUDE 报告数不等于故障率。

## 30 秒结论

ECHELON 3000 是出厂不含钉仓的一次性电动切割吻合平台。K213633 给出初代监管身份，K241629 锁定六个 Compact/Standard/Long 与 45/60 mm 组合型号。它的核心不是“电动”两个字，而是电动关节、击发控制、触觉/声音反馈与 GST 钉仓共同构成的系统。

## 1. 产品身份与监管锚点

- 制造商：Ethicon Endo-Surgery, LLC
- 集团：Johnson & Johnson MedTech
- 当前公开状态：J&J EMEA 官方比较页仍列 ECHELON 3000；后续 ETHICON 4000 单列，不据此推断各地区停售/在售

| 监管记录 | 日期 | 范围 | 来源 |
|---|---|---|---|
| K213633 | 2022-04-08 | ECHELON 3000 45mm Stapler, ECHELON 3000 60mm Stapler | [E01](#e01) |
| K241629 | 2024-07-03 | ECHELON 3000 six Compact/Standard/Long models | [E02](#e02) |
| K252739 | 2025-12-17 | 后续 ETHICON 4000 45mm + 3D reloads；不是 ECHELON 3000 | [E09](#e09) |

### 型号与 UDI 对照

| 型号 | Primary DI |
|---|---|
| ECH45C | 10705036034995 |
| ECH45S | 10705036035008 |
| ECH45L | 10705036034964 |
| ECH60C | 10705036034971 |
| ECH60S | 10705036035015 |
| ECH60L | 10705036034988 |

## 2. 技术架构与主机—耗材关系

六排交错钉、一次锂电池、最多 12 次击发、无钉仓/错误钉仓防击发，以及 45/60 mm 配套 GST 钉仓，构成可分析的整机—耗材关系。后续 ETHICON 4000 已引入 3D/2D 混合钉排和可变弯砧，这些特征不能回写到 ECHELON 3000。

| 组件 | 公开角色 | 证据 |
|---|---|---|
| ECHELON 3000 stapler | 无菌单患者使用电动切割吻合器；六型号；不含钉仓出厂 | [E01](#e01)、[E02](#e02) |
| Primary lithium battery pack | 使用前安装的一次锂电池组 | [E01](#e01) |
| GST45/GST60 reloads | 45/60 mm 配套钉仓；W/B/D/G/T 颜色与规格 | [E01](#e01)、[E04](#e04) |
| Embedded software / PCBA | 电动关节、击发、Home、触觉与声音反馈 | [E01](#e01)、[E05](#e05) |

**未公开部分**：控制软件源代码、负载—速度映射、组织厚度自动判断能力、各档位电机电流与报警阈值。不得把软件反馈写成已证实智能组织识别。

## 3. 核心参数与逐条证据

完整原文、文档版本、页码/表号和工程意义见对应 JSON。这里保留研发阅读所需的最小证据链。

| 参数 | 公开值 | 适用型号与条件 | 证据位置 |
|---|---|---|---|
| 六型号监管身份 | ECH45C/S/L 与 ECH60C/S/L | ECHELON 3000 六型号；K241629 Special 510(k) | [E02](#e02)，Clearance letter and 510(k) Summary p1，A 级，verified |
| 45 mm 标称钉合线与切割线 | 钉合线约 45；切割线约 42 | ECH45C/S/L；FDA 标称近似值；不是论文实测值 | [E01](#e01)，510(k) Summary — Device Description，A 级，verified |
| 60 mm 标称钉合线与切割线 | 钉合线约 60；切割线约 57 | ECH60C/S/L；FDA 标称近似值；论文实测切割线 53.4 mm 另列冲突 | [E01](#e01)，510(k) Summary — Device Description，A 级，verified |
| 钉排结构 | 六排交错钉，切割线两侧各三排 | ECHELON 3000 + 兼容钉仓；K213633/K241629；传统 B-Form，不是 ETHICON 4000 的 3D 钉 | [E02](#e02)，510(k) Summary p1–2 — Device Description / Technological Comparison，A 级，verified |
| 轴长 | Compact 28；Standard 34；Long 44 | 六型号分别对应三种轴长；J&J 官方产品比较表 | [E04](#e04)，ECHELON 3000 Stapler System comparison table，C 级，vendor_verified |
| 关节活动范围 | 官方 >110；论文实测 45 mm 112、60 mm 114 | ECHELON 3000；官方当前页与厂商员工论文两种公开口径并列 | [E05](#e05)，Results Table 1 — Comparisons of ECH3 and SGN，B 级，vendor_verified |
| 钳口开口 | 45 mm 19.5；60 mm 22.8 | ECHELON 3000；厂商员工论文 metrology；不得外推为临床结局 | [E05](#e05)，Results Table 1 — Comparisons of ECH3 and SGN，B 级，vendor_verified |
| 最大击发次数 | 单台器械单次手术最多 12 次击发 | ECHELON 3000；J&J 官方比较表；每次需兼容钉仓 | [E04](#e04)，ECHELON 3000 Stapler System comparison table，C 级，vendor_verified |
| 兼容钉仓 | GST45/GST60 的 W/B/D/G/T 系列；45 与 60 mm 不得错配 | ECHELON 3000；K213633 未改变既有钉仓；官方页列出配套代码 | [E04](#e04)，Associated Reloads comparison table，C 级，vendor_verified |
| 钉成形 | B-Form | ECHELON 3000；J&J 官方比较表；ETHICON 4000 的 3D/2D 混合钉排不属于本产品 | [E04](#e04)，ECHELON 3000 Stapler System comparison table，C 级，vendor_verified |
| 电池与供电 | 随附一次锂电池组，使用前安装；电池驱动关节与击发 | ECHELON 3000；按 IFU 的 Battery Pack Disposal 处置 | [E02](#e02)，510(k) Summary p1 — Device Description，A 级，verified |
| 钉仓包装与防误击发 | 出厂不带钉仓；防止已用/错误安装钉仓再次击发及无钉仓击发 | ECHELON 3000；使用前安装兼容钉仓 | [E01](#e01)，510(k) Summary — Device Description，A 级，verified |
| 电动控制与反馈 | 嵌入式软件、电动关节、Home 按钮、触觉提示、击发速度变化 | ECHELON 3000；相对 ECHELON FLEX Powered Plus predicate 的公开差异 | [E01](#e01)，510(k) Summary — Comparison of Technological Characteristics，A 级，verified |
| 2024 Shifter Plate 变更 | 换挡板尺寸与材料变化；非患者接触件；适应证与基本科学原理不变 | ECHELON 3000（K241629）；Special 510(k)；换挡板在击发与关节模式间切换 | [E02](#e02)，510(k) Summary p2–3 — Technological Comparison / Tests，A 级，verified |

## 4. 公开验证、论文与临床证据

2022 年厂商员工论文给出关节角度、钳口开口和台架性能，是工程研究的重要入口，但全部作者都属于 Ethicon。NCT05519215 的 244 例前瞻性上市后队列已经完成，注册页却没有结果表。现在最错误的写法就是“244 例证明安全有效”。

- **K213633 台架与动物**：成形钉高、吻合线完整性、闭合力、吻合线目视；急性止血和组织愈合生存研究；未依赖临床性能数据。（[E01](#e01)）
- **生物相容/电气/EMC/人因**：K213633 报告符合预期用途与相关标准；具体结果数值未在摘要公开。（[E01](#e01)）
- **K241629 设计变更验证**：Shifter Plate 换挡闭合力、强度、装配销接和循环磨损；性能确认满足预定要求。（[E02](#e02)）
- **厂商员工论文**：虚拟骨盆模型、离体猪回肠/胃/结肠、台架稳定性和 45 名医生问卷；属支持性非临床证据，存在制造商利益冲突。（[E05](#e05)）

### 论文

**Improving Performance and Access to Difficult-to-Reach Anatomy with a Powered Articulating Stapler**

- 关系：ECHELON 3000 与 Signia 的虚拟模型、离体组织、台架和 45 名外科医生模拟后问卷
- 结果：报告关节范围、钳口开口、密封压力、厚组织钉成形、抓持力和末端稳定性差异；45 名医生参与模拟评价。
- 边界：全部作者为 Ethicon 员工；非人体临床结局研究，作者明确仍需临床研究。

### 临床试验注册

**NCT05519215 · A Multi-Center Evaluation of the ECHELON 3000 in General Abdominal and Thoracic Lung Resection Procedures**

- 状态：COMPLETED；实际入组 244 例；多中心、前瞻性、观察性队列；腹腔镜袖状胃切除或肺切除；30 天设备相关 SAE 主要终点
- 时间：2023-03-22 至 2025-01-08；最近更新发布 2026-01-12
- 结果：`hasResults = false`。注册页无结果表，不得将完成入组写成安全性/有效性已证实；赞助方为 Ethicon Endo-Surgery。

## 5. 上市后安全信号

- MAUDE 精确品牌查询：1617 条（[E07](#e07)）。品牌级报告计数，不是故障率、召回数或因果结论；未在本轮完成全量逐条分类。
- 召回查询：所执行精确查询均 HTTP 404 No matches found；不等于无召回。（[E08](#e08)）

## 6. 耗材与商业模式

每例成本不是一把吻合器价格，而是 ECH 主机加实际使用的 GST 钉仓数量与规格。最多 12 次击发只是上限，不是典型用量。采购调研要同时记录主机、钉仓、钉高/颜色与实际击发次数。

- 已核实：一次性电动吻合器出厂不含钉仓，最多 12 次击发；主机与 GST 钉仓形成直接耗材关系。
- 未核实：单台器械与单只钉仓采购价、每例实际击发次数、钉高/颜色选择比例、电池处置成本、利润率与渠道报价。
- 价格线索交接：产业深度 Agent：按 ECH 主机和 GST 钉仓分别收集采购价，并以实际击发次数计算每例耗材成本，不能用“一把吻合器价格”代替全例成本。

## 7. 研发人员下一步该查什么

### 电动击发如何随组织负载调整？

当前证据：K213633 仅公开 Motor Firing Speed Change 和嵌入式软件；未公开负载—速度曲线。

下一步：获取 IFU 与原始 bench 数据，按组织厚度、关节角度和击发阶段测量速度/电流。

### 标称 57 mm 与论文实测 53.4 mm 切割线如何统一？

当前证据：K213633 给约 57 mm，2022 论文 Table 1 给 ECH3 60 mm cutline 53.4 mm；45 mm 也有约 42 与 41.4 两种口径。

下一步：以最新 IFU 图示明确“标称钉仓长度、有效切割长度、论文量测方法”，不得替换为单一假精确值。

### 244 例上市后队列结果何时可用于研发？

当前证据：研究已完成但 hasResults=false。

下一步：等待 ClinicalTrials.gov 结果或正式论文，按 LSG 与肺切除分层提取设备相关 SAE，不能提前填 0。

## 8. 冲突与资料缺口

- **切割线长度**：FDA 标称约 42/57 mm，厂商员工论文实测 41.4/53.4 mm；保留标称与量测口径，不做静默替换。
- **关节范围**：J&J 当前页 >110°，论文实测 112°/114°；可并存，均非独立临床性能。
- **临床完成与结果公开**：NCT05519215 已完成 244 例但无结果发布，完成不等于有效。
- **ETHICON 4000**：后续产品含 3D/2D 混合钉排和可变弯砧，不得回写到 ECHELON 3000。

### 尚未公开或本轮未取得

- 最新完整 IFU 与钉高/组织厚度选择表
- NCT05519215 结果表或正式论文
- 全部 MAUDE 记录的故障模式与型号分层
- 电动击发控制算法与组织反馈能力
- 专利—产品对应关系
- 主机与 GST 钉仓采购价及实际击发次数
- 各地区当前销售状态与 ECHELON 4000 换代节奏

## 9. 来源索引

<a id="e01"></a>**E01 · [FDA 510(k) K213633 — ECHELON 3000 45mm and 60mm Stapler](https://www.accessdata.fda.gov/cdrh_docs/pdf21/K213633.pdf)**  
FDA；510k_summary；A 级；版本 K213633。Initial ECHELON 3000 clearance 2022-04-08; device description, reloads, powered articulation and verification scope.

<a id="e02"></a>**E02 · [FDA 510(k) K241629 — ECHELON 3000 six models Special 510(k)](https://www.accessdata.fda.gov/cdrh_docs/pdf24/K241629.pdf)**  
FDA；510k_summary；A 级；版本 K241629。Six ECH models, 2024-07-03; shifter-plate dimensional/material change; no intended-use change.

<a id="e03"></a>**E03 · [openFDA UDI — ECHELON 3000 six exact models](https://api.fda.gov/device/udi.json?search=version_or_model_number:ECH45C%20OR%20version_or_model_number:ECH45S%20OR%20version_or_model_number:ECH45L%20OR%20version_or_model_number:ECH60C%20OR%20version_or_model_number:ECH60S%20OR%20version_or_model_number:ECH60L&limit=50)**  
FDA openFDA；udi；A 级；版本 openFDA last_updated 2026-12-01。Six exact model records and primary DIs; source last_updated 2026-12-01.

<a id="e04"></a>**E04 · [J&J MedTech EMEA — ECHELON FLEX ENDOPATH and ECHELON 3000 comparison](https://www.jnjmedtech.com/en-EMEA/product/echelon-flex-endopath-staplers)**  
J&J MedTech / Ethicon；official_product_page；C 级。Official comparison lists ECHELON 3000 codes, GST reloads, 28/34/44 cm shafts, >110°, six rows, 12 firings and B-Form; accessed 2026-12-23.

<a id="e05"></a>**E05 · [PubMed/PMC PMID 36082377 — Powered articulating stapler performance study](https://pmc.ncbi.nlm.nih.gov/articles/PMC9447447/)**  
Medical Devices: Evidence and Research / PMC；preclinical_paper；B 级；版本 PMID 36082377; PMCID PMC9447447; DOI 10.2147/MDER.S379717。Manufacturer-authored bench/simulation/survey study; all authors are Ethicon employees; not human clinical outcomes.

<a id="e06"></a>**E06 · [ClinicalTrials.gov NCT05519215 — ECHELON 3000 post-market study](https://clinicaltrials.gov/study/NCT05519215)**  
ClinicalTrials.gov；clinical_trial_registry；A 级；版本 NCT05519215 / ESC202103; version holder 2026-12-15。Completed prospective observational cohort, actual enrollment 244; hasResults false in API version holder 2026-12-15; no posted outcome results.

<a id="e07"></a>**E07 · [openFDA MAUDE — ECHELON 3000 exact brand query](https://api.fda.gov/device/event.json?search=device.brand_name:%22ECHELON%203000%22&limit=1)**  
FDA openFDA；maude；B 级；版本 openFDA last_updated 2026-12-09。1,617 brand-level reports at execution; not incidence or causality; source last_updated 2026-12-09.

<a id="e08"></a>**E08 · [openFDA Recall — ECHELON 3000 exact product-description query](https://api.fda.gov/device/recall.json?search=product_description:%22ECHELON%203000%22&limit=10)**  
FDA openFDA；recall_query；B 级；版本 query executed 2026-12-23。HTTP 404 No matches found for this exact query; ECH45/ECH60 exact queries also no matches; not proof of no recalls.

<a id="e09"></a>**E09 · [FDA 510(k) K252739 — ETHICON 4000 45mm and 3D reloads](https://www.accessdata.fda.gov/cdrh_docs/pdf25/K252739.pdf)**  
FDA；510k_summary；A 级；版本 K252739。Successor/reference generation cleared 2025-12-17; 3D/2D rows and curved-anvil toggle must not be backfilled into ECHELON 3000.

<a id="e10"></a>**E10 · [PR Newswire / Ethicon — ECHELON 3000 US launch](https://www.prnewswire.com/news-releases/ethicon-launches-next-generation-echelon-3000-stapler-designed-for-exceptional-access-and-control-301561714.html)**  
Ethicon / PR Newswire；launch_press_release；C 级；版本 301561714。US launch announced 2022-06-06; relative 39% aperture and 27% articulation claims are vendor comparisons, not independent outcomes.

## 交付边界

Research-only additive files. No production database, public template, deployment or common PDF generator modified.

机器可读档案：`docs/data/surgical-flagships/echelon-3000.json`。验收：`python3 verifier/v18/verify.py`。
