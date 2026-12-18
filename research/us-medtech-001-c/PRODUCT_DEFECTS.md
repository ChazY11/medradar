# MedRadar 真实产品缺陷与研究风险台账

范围：US-MEDTECH-001-C 只读实测。证据见 `evidence/medradar/probes.json` 及本地可复现 raw 快照。记录数不是销量、采用率或故障率。

## MR-C-001：HARMONIC 品牌被解析成错误公司的康复设备（P0，身份错配）

- 复现：`https://medradar.icu/device?query=HARMONIC`，2026-12-17 HTTP 200。
- 实际：页面标题和主体为 Harmonic Bionics, Inc. 的 `Harmony SHR™`，DI `00850039266126`，产品码 IKK，属于康复/助行臂支持，不是 Ethicon 超声刀。
- 对照：`/search?q=HARMONIC` 能进入超声外科产品码 LFL，其中列出 Ethicon 的 Harmonic 品牌；openFDA `device_name:(HARMONIC)` 可返回 K200841 等 Ethicon 记录。
- 影响：若研发人员直接引用该设备页，会把康复设备身份、论文、失效与技术缺口误接到 HARMONIC 超声刀。R01 禁止引用该错误档案的任何参数。
- 研究绕过：使用 LFL 产品码入口、Ethicon 法定申请人、具体 K 号/HAR 型号与 FDA 原件交叉定位；需要后续产品修复时，应优先处理品牌同名跨公司消歧，而不是增加 HARMONIC 特例。

## MR-C-002：da Vinci 5 与 OTTAVA 在 UDI 设备页无直接命中（覆盖缺口，不等于器械不存在）

- 复现：`/device?query=da+Vinci+5` 与 `/device?query=OTTAVA` 均返回“没有找到”。
- 边界：da Vinci 5 页面提示研究记录中存在相关主题；openFDA 可查到 IS5000 的 K232610、K243641 等记录，因此应以法定型号 `IS5000` 和 K 号继续查，而不是把“da Vinci 5 无 UDI 命中”写成“未获 FDA 许可”。OTTAVA 无命中也不能反推其监管状态，需要以企业公告、临床试验和 FDA 数据库另行核验。

## MR-C-003：Mako 默认设备命中是软件安装盘，不是完整机器人平台（粒度风险）

- 复现：`/device?query=Mako` 命中 `Shoulder 1.5 Installation Disk`，DI `07613327683653`，产品码 OLO。
- 判断：命中并非错误公司，但默认结果只是 Mako Shoulder 的一个 UDI 组件，不能代表机器人主机、导航、机械臂、应用软件和植入物全套系统。R08 按 K 号和应用代际拆分 Total Knee、Total Hip、Partial Knee、Shoulder、Spine。

## MR-C-004：Signia 的设备证据链存在“UDI 有、批文关联无”的断点

- 复现：`/device?query=10884521845497` 正确命中 Covidien Signia SIGCIRXL，但设备页显示 0 条关联批文和 0 条规格；openFDA 可独立查到 SIGCIRXL 对应 K240881。
- 影响：页面自身已经说明“注册表没把批文连过来，不是没有批文”，这一提示是正确的；研发工作流仍需要手工把 DI → 型号 → K 号重新接合。R04 使用 K240881 原件，不把 0 条规格写成厂家没有公开规格。

## MR-C-005：搜索页与设备页回答层级不同，容易被误当同一答案

- HARMONIC、Sonicision、ECHELON、Signia 的 `/search` 默认进入产品码聚合页；`/device` 才进入单台 UDI 或 K 号档案。前者适合找候选品牌与产品码，后者才适合型号级证据。
- 风险：产品码级 MAUDE 计数包含不同厂家和型号，不能迁移为某一台设备的失效率。报告只把这些计数用于“检索范围与缺口说明”，安全分析以具体 MAUDE/召回原文为准。

## MR-C-006：Sonicision 的 UDI—批文断链与默认型号粒度

- 复现：`/device?query=Sonicision` 命中 SCD396，DI `20884521052663`，但显示 0 条关联批文和 0 条规格；openFDA 可独立找到 K101797、K141371、K153371 等记录。
- 影响：默认 UDI 只是初代一个包装/型号，不能代表 Curved Jaw 或 Sonicision 7 全家族。R02 用 SCD/SCDA/SCD7A 分层，避免将 0 条批文误读为未获许可。
- 与 MR-C-004 的关系：Signia 与 Sonicision 都存在 UDI—K 号连接缺口，说明需要型号级关联与兼容矩阵，而非简单增加品牌映射。

## MR-C-007：研究筛选有效，但深度报道公司参数被忽略

- 实测：`/research?q=Sonicision` 返回“筛 Sonicision：0 条”，证明研究筛选会执行并报告 0，而非静默忽略 q。
- 实测：`/intel?q=Ethicon`、`/intel?q=Covidien`、`/intel?q=Intuitive` 三个请求返回完全相同的波士顿科学内容，且页面明示“这一页不需要你输入任何关键词”。这意味着 `/intel` 的公司 q 参数没有形成公司过滤，召回/情报研究不能据此声称覆盖目标公司。
- 影响：R01/R02/R06 的召回和情报不能靠 `/intel` 定向获得，必须回到 FDA recall 原文、MAUDE 和厂商安全通告。

## MR-C-008：血缘的 K 号边界与证据类型是有效约束，但品牌查询会误导

- 实测：`/lineage?q=K160176` 返回“没有声称前代”，同时列出 K182475、K201672、K202864、K241219 四份后继。页面明确区分等同性章节与正文提及 K 号，且声明 predicate 不等于技术前代或所有权，这一证据约束是正确的。
- 实测：`/lineage?q=HARMONIC` 返回“这不是一个 K 号的写法”，说明品牌名不能直接查血缘。研发需先映射到 K 号，不能据品牌无结果推断没有代际关系。
- 结论：血缘可作为监管关系证据，但不能替代技术代际研究。R04 把 Signia 手柄、软件、适配器、钉仓分开，正是为了避免把 predicate 直接当技术前代。

## MR-C-009：De Novo 与 UDI 覆盖结构不适配

- 实测：`/device?query=OTTAVA` 无直接命中，但 FDA DEN250068 已授权 OTTAVA。该产品于 2026-07 获授权，首个商业安装于 2026-11 公布，说明 UDI 无命中只是覆盖结构问题，不能作为监管状态判断。
- 影响：后续系统应把 De Novo 文号、产品代码 SIR 和 table-integrated 实体纳入设备搜索，否则新型床旁机器人会在检索中消失。

## 待继续核验

- `/intel` 若要承担公司级召回检索，需要增加公司过滤或直接 FDA 召回 ID 链接；目前页面更像编辑型深度报道，不是公司召回数据库。
- `/lineage` 后续是否覆盖软件、适配器与装载单元的补充批准，需要逐型号核对，不能由 K 号关系图自动推断。
- 后续应将本目录的结构化元数据映射到生产深度报道系统，而不是直接部署本研究目录。
