> **ROLE 更正（2026-12-19 Founder FLAGSHIP-002 指令）**：本文件为历史记录；文中“ROLE 02”作为技术整合/唯一生产发布负责人的称谓已过时。当前角色：ROLE 01 产业深度，ROLE 02 工程建设/研究引擎/数据，ROLE 03 技术整合/前端/唯一常规生产发布。生产发布由 ROLE 03 统一负责。详见 docs/flagship-002/ROLE-ALIGNMENT.md。

# SHOWCASE-001 · 产业内容状态（ROLE 03）

更新时间：2026-12-19 12:05 CST（服务器 UTC 2026-12-18T18:55Z）。负责人：PROMETHEUS / 产业内容总负责人。
本文件记录已完成内容、核验范围与未解决问题；不把抽检写成全量核验，不把抓取记录数写成独立来源/有效档案。

## 1. 今日首页情报质量问题 — 根因与修复
**现象**：独立测试看到首页首条为 PADCEV + Keytruda 日本围手术期获批；随后线上首页首条为 EVS Launches AssureFaceMatch（生物认证），另见 ARMOUR Families 慈善资助、FirstComm 云通信、Atlas Protocol 多肽平台等，与 MedRadar 医疗器械定位相关性有限。

**生产数据证据（2026-12-19 查询）**：
- PADCEV 事件：event_type=product_launch，source_id=news_prnews_health，importance=0.35，first_detected_at=2026-12-18T14:14:38+00:00。
- EVS 与 ARMOUR：同为 product_launch / news_prnews_health / importance=0.35，first_detected_at=2026-12-18T18:16:19+00:00。
- 近 24h 事件源分布：openfda_recall 17、news_prnews_health 6、bfarm_fsn 5、usaspending_procurement 3、cninfo 3、fda_device_alerts 3、news_prnews_health licensing 2、sec_edgar 1。

**根因（机制级，不是单条样本）**：
1. `/api/radar/events` 按首次发现时间返回近 24h 事件（limit 200），不判断行业相关性。
2. `front.py` 前端 `typeRank` 把所有 `product_launch` 一律排在最高层（0），高于安全（2）、专利（3）等；随后才比较 importance、sourceRank、detected_at。PRNewswire health 的所有产品/授权通稿因此可以占据首条。
3. 已有的 PRNewswire 器械关键词门槛只存在于 `research_tasks.py`（用于是否生成研究任务），首页没有使用。
4. event_type 由文本抽取器给出，product_launch/licensing 并不等于「医疗器械产品」。

**修复（独立 PR #1327，已合并 main `f80af240110c7c253b5e05186dbe180acf278a61`）**：
- 新增 `medradar/radar/event_focus.py`：十个重点方向（患者监护、呼吸麻醉、影像超声、心血管介入、电生理消融、外科能量、吻合器/微创、医疗传感器、材料制造、战略并购）的共享器械/技术信号词；仅对 generic newswire（news_prnews*、businesswire、globenewswire）做门槛：title+summary 无器械信号 → `focus=off_topic`；FDA/openFDA/SEC/CNINFO/MedTech Dive/MDO 等 curated source 直接 `focus=core`。
- `/api/radar/events` 每条新增 `focus` 与 `focus_reason`（summary 列按 schema 存在性读取，兼容旧测试夹具）。
- 首页排序先看 core/off_topic，再按原有 typeRank/importance/sourceRank/detected_at；今日首条只从 core 取；off_topic 只进入次级「其他行业事件」栏，不删除记录便于追溯。服务端兜底 `_front_recent_events` 同样优先 core。
- `research_tasks.py` 复用同一 `DEVICE_SIGNAL_TERMS`，消除两套词表。
- 测试：新增 `tests/test_event_focus_ranking.py`（PADCEV/EVS/ARMOUR/云通信/多肽→off_topic；Medtronic catheter→core；curated→core；前端 lead 不被 off-topic 抢占）；相关 15 tests passed。

**部署状态（2026-12-19 12:05 CST 更新）**：ROLE 02 已统一发布生产运行版本 `b41ac85daad9713dfeb5a1c02abea3dd017b7a66`（含本 PR #1327 及后续 #1350 相关性收紧、#1353 监管排序修正）。线上 `/api/radar/events` 已返回 `focus` 字段；首页已验证首屏从 EVS/PRNewswire 通稿变为 BfArM 医疗器械安全通告（PADCEV/EVS 标为 off_topic，仍保留在次级栏）。发布冻结仍生效，后续部署由 ROLE 02 统一负责。

## 2. 采集、分类、排序、去重、时间与推荐机制审计
| 环节 | 现状 | 问题/动作 |
|---|---|---|
| 采集 | 事件来源 22 个；source_state 25 条记录 | 来源健康见第 3 节；PRNewswire health 是噪声入口，但保留跨领域线索 |
| 分类 | event_type 抽取产出 9 类；product_launch/licensing 可来自通稿 | 首页/API 新增 focus 分层；未改动原始 event_type 或删除事件 |
| 排序 | 前端 typeRank→importance→sourceRank→detected_at；后端按 detected_at DESC | 修复前无相关性前置；修复后 focus(core/off_topic) 前置，保留原有专业媒体优先规则 |
| 去重 | API 统计相同标题 `title_collisions`（相同标题不证明同事件）；2026-12-19 新增安全去重：同来源+显式身份键（accession/announcement_id/recall_number/res_event_number/notice_id）折叠，新增 `duplicate_count`；跨来源与仅同标题不合并 | 审计：2,373 事件中 55 组同标题/72 多余行，多为不同公告/文件；2 对同来源同 accession 为真重复；1 组 openFDA K260651 证据 URL 指向 K262916 属待查采集异常；见 `EVENT-DEDUPE-AUDIT-2026-12-19.md` |
| 时间 | 首页显示来源日期/首次发现；事件卡区分 date、source_published_at、detected_at、listing_date；研究事实已增加历史补录说明 | 时间语义保留；注意「来源日期早于发现」不是错误；历史补录事件报告已显示「台账首次发现」 |
| 推荐 | 首页是固定编辑规则+重要性，无个性化推荐 | focus 仅解决领域相关性和展示位置；后续可按用户角色/关注领域排序 |

## 3. 情报新鲜度与来源状态（生产 `source_state` 实查）
**不能宣称所有来源正常。** 真实状态分层如下（时间为 UTC；`last_observed_update_at` 是系统观测到上游更新的时间）：
- **近期 OK 且有新观测**：bfarm_fsn（OK，检查 2026-12-18T18:15:15，更新 2026-12-17T20:13）、fda_device_alerts（OK，18:15:50，更新 18:15:50）、mhra_fsn（OK，18:15:33，更新 2026-12-15T17:12）、openfda_recall（OK，18:14:18，更新 18:14:18）、openfda_pma（OK，18:14:18，更新 18:14:18）、openfda_maude（OK，18:14:18，更新 18:14:18）、pubmed（OK，16:03:28，更新 16:03:28）、crossref（OK，14:54:04，更新 14:54:04）、preprints（OK，15:58:16，更新 15:58:16）。
- **检查 OK 但上游观测更新较旧（可能是上游无更新，也可能是采集/解析问题未区分）**：philips_official（检查 2026-12-18T18:01:02 OK，最后观测更新 2026-11-30T14:13:23）；uspto_patents（last_checked 2026-12-17T22:14:14，last_run_outcome=None，最后观测更新 2026-12-12T07:08:57）；openfda_device（OK，检查 2026-12-18T01:43:57，最后观测更新 2026-12-15T01:36:17）；mhra_alerts（检查 18:14:39，outcome=None，更新 2026-12-09T16:27:28）；health_canada（检查 18:14:57，outcome=None，更新 2026-12-08T18:28:05）；news_mpo/news_odt/news_devicetalks/news_medcity（更新停留在 2026-12-08）。
- **故障/部分**：openalex（ENABLED/PARTIAL，consecutive_failures=917，最后成功 2026-12-06T03:47:18）→ 不是正常；draeger_official（BLOCKED/FAILED，consecutive_failures=1987，最后成功 2026-11-19T13:07:51，sitemap 403 Forbidden）→ 采集被上游拒绝，不能宣称有更新；gehealthcare_official（BLOCKED，enabled=0，robots/newsroom 403，按策略禁用）→ 无官方站更新。
- **结果未记录/不能判断正常**：cninfo_announcements、openfda_510k、usaspending_procurement、uspto_patents、mhra_alerts、health_canada、news_* 等 `last_run_outcome=None`；仅有 last_checked 时间，不能据此宣称数据源健康。
- 事件台账中部分来源的最新事件时间：uspto_patents 2026-12-12T07:08:53Z（413 条）、openfda_510k 2026-12-14T21:11:46Z（375 条）、openfda_pma 2026-12-14T21:11:46Z（255 条）、usaspending_procurement 2026-12-18T16:15:31Z（319 条）、bfarm_fsn 2026-12-17T20:13:01Z（41 条）、mhra_fsn 2026-12-15T17:12:49Z（35 条）、fda_device_alerts 2026-12-18T18:15:37Z（15 条）。

## 4. 旗舰研究案例（3 个方向）
- **A · GE HealthCare 高端超声与 Voluson**：现有报告 [D01](https://medradar.icu/library/D01) + 旗舰摘要 [A-ge-ultrasound.md](flagship/A-ge-ultrasound.md)。已独立核验 openFDA 5 个 K 号（K192159、K250543、K252328、K261933、K262393）与 PubMed 2 篇（26664006、37202178）；其余来源/论断未全量核验。
- **B · 美敦力 vs 强生 外科能量、吻合器与微创外科**：新编 [B-surgical-energy.md](flagship/B-surgical-energy.md)；基于 openFDA 实查的 17 条 510(k) 记录（LigaSure/Signia/Tri-Staple/Endo GIA 对 Harmonic/Echelon/ENSEAL/Proximate），明确排除了错误归属的 K112584（申请人为 Intuitive Surgical）；技术参数、临床优效、专利应用关系均标为未知/待核验，专属深度报告尚未进入 36 份 library manifest（下一轮补齐）。
- **C · 迈瑞、飞利浦、GE HealthCare 患者监护**：现有 [A01](https://medradar.icu/library/A01)、[A02](https://medradar.icu/library/A02)、[A04](https://medradar.icu/library/A04)、[A05](https://medradar.icu/library/A05)、[A06](https://medradar.icu/library/A06) + 旗舰摘要 [C-patient-monitoring.md](flagship/C-patient-monitoring.md)。独立核验 A01 的 8 个 K 号、A02 的 4 个 K 号；Philips 专属 K 号与完整报告尚未核验/补齐，A04/A05/A06 仍待逐条核验。

## 5. 已上线 36 份报告独立核查（核验范围 ≠ 全量）
- 清单：研究中心 manifest 共 **36 份**（2026-12-19 12:05 复核）（A 6、B 10、D 10、E 10）。用户所说「30 份」对应原有 B/D/E 30 份；A 方向 6 份为重建补研，合计 36 份。
- 结构审计（36/36）：HTML 与 PDF 均存在；共 920 个来源条目；**source_id 缺号已从 810/920 回填到 0/920**（B/D/E 30 份各来源生成 `B01-S01` 形式稳定编号；A 6 份原有编号保留）；**174/920 来源 URL 不在正文 HTML href 中**，但来源表由 manifest 完整渲染，仍需人工抽检 URL 有效性。机读明细：[content-audit.md](content-audit.md)。
- 真实质量标签：见 [QUALITY-LABELS.md](QUALITY-LABELS.md) 与 [quality-labels.md](quality-labels.md)。当前 manifest 36 份 `evidence_verified` 全为 false，保持诚实；D01/A01/A02 标为 `partial_independent_verification`，其余 33 份 `not_independently_verified`。
- 独立核验结果：D01 5/5 FDA + 2/2 PubMed；A01 8/8 FDA；A02 4/4 FDA；B 旗舰 17 条 FDA 510(k) 实时查询通过。未发现编号不存在，但不代表未查的引用/数字无误。
- **PubMed 核验与更正（2026-12-19）**：102 个唯一 PMID 修复后 102/102 存在；但标题一致性审计发现 B06–B10 共 19 个错链（指向无关论文），本轮已修正 5 个，14:10 追加 2 个，14:25 再批量修复 11 个；第 19 个（B08 29728389 → 30190206 TARGET All Comers）本轮回补，**19/19 已修复**；`tools/audit_pubmed_citations.py` 重跑实测 **错链 0 条**（old PMID 全部为重合度 0.00 的条目，现为 0）、低重合待确认 5 条（均为描述性短标题，已逐条确认同一论文）；详见 `PUBMED-TITLE-MISMATCH-2026-12-19.md`。存在性 ≠ 引用正确性。
- **2026-12-19 12:05 增量核验**：36 份报告 manifest 中 155 个唯一监管/试验编号全部在权威注册库实时查到存在：130 个 FDA K/P 编号（openFDA 510k/pma）、24 个 NCT（ClinicalTrials.gov v2）、1 个 DEN（openFDA 510k 收录）；详见 `REGULATORY-ID-VERIFICATION.md`。这是编号存在性核验，不是报告论断/型号/数字全文核验。
- **未做/未完成**：未逐篇读取 36 份报告全部 920 个来源 URL；未逐条核对所有数字、型号、图表与结论；未验证 AI 生成参考文献（当前全部 155 个编号存在，但未与每条结论逐句对应）；A 的 `claim_spotcheck_pending`、B 的 `source_link_check_pending`、D/E 的 `structural=warn` 仍存在（B10 的 `missing_method` 已核实为过时标记并移除：HTML/TOC 有「2. 范围与方法」）。

- **来源 URL 可达性（2026-12-19 12:50；13:05 更新）**：对 169 个未在正文直链的唯一 URL 做 HEAD/GET：90 个 2xx/3xx，79 个非 2xx/3xx（200×68、203×22、403×32、404×31、429×2、网络错误×14；GET 复核 FDA PDF 6 个例子确认 404）。明细与修复清单见 `SOURCE-URL-CHECK-2026-12-19.md`；403/429/网络错误不等于坏链。2026-12-19 14:10 原 35 个 404 条目中 30 个已替换/修复：28 个 200/206 验证（含 E07-S14 Medtronic UNiD 官方 200）+ E01-S03/E02-S24 官方页（本机 403/429 访问受限，待浏览器复核）；剩余 5 个均为访问/查询边界：4 个 fda.gov/accessdata 反爬跳转（D09-S02、D09-S03、E07-S02、E06-S12）+ 1 个 B04-S40 openFDA 无匹配查询边界；不再有未查证的 404。见 `SOURCE-404-FIXES-2026-12-19.md`。

## 6. 五分钟浏览 MedRadar 能得到什么（验收问题）
一位中国医疗器械研发总监用 5 分钟可带走：
1. **监管代际不是营销口号**：D01 的 5 个 K 号显示 Voluson E6/E8/E10 → Performance → Expert → Signature 的审批锚点；Expert 硬件共享但探头/功能分层；AI 验证是申报数据集达标，不等于跨医院优效。
2. **患者监护架构拆分**：A01 将 CARESCAPE 拆成主机 + 微模块 + DOCK + Canvas 中央站；Masimo A02 把 SpO2 难点定位到运动、低灌注、肤色分层，而不是「更准」两字；可据此列研发验证矩阵。
3. **外科能量竞争图**：B 旗舰的 17 条 FDA 记录给出 LigaSure/Signia/Tri-Staple 与 Harmonic/Echelon/ENSEAL/Proximate 的申请人、日期与产品码锚点；可据此决定下一步查哪份 510(k) summary、哪一种能量/钉高路线。
4. **首页/日报的新鲜度与证据边界**：修复后（待发布）通稿不再抢占首条；报告/事件都标明未知、缺口与历史补录；来源故障不掩盖。
5. **下一步可追踪入口**：36 份深度报告（部分核验标签明确）、1,548 个自动研究主题、9 类事件、22 个事件来源 ID；宣传数字严格使用 `BRAND-DATA-VERIFIED.md` 的口径。


- **事件身份冲突（2026-12-19 发现）**：`openfda_510k` 375 行中 33 行 evidence 含多个 K 号（最多 19 个）；根因 `Event.event_id` 未含 K/P/accession 等显式身份，同申请人同日多批文被 upsert 合并。已在代码中把显式身份键纳入 event_id，并新增 8 个测试（PR 见 EVENT-IDENTITY-COLLISION-2026-12-19.md）；生产迁移（备份→recompute_event_ids --dry→--apply）尚待发布窗口，历史被吞掉的 K 号需补录。

## 7. 未解决/下一步（按优先级）
1. **发布 #1327 并验证首页**：由 DeepSeek 技术整合 Agent 解除/执行统一发布后，验证生产 `/` 首条非 off-topic、`/api/radar/events` 带 `focus` 字段；当前冻结中，未完成线上验证。
2. **补齐旗舰 B/C**：将 B 外科能量简报升级为正式 library 报告（需技术参数/临床/专利逐条核验）；补 Philips IntelliVue、Mindray BeneVision 官方证据；补 A04/A05/A06 K 号核验。
3. **报告结构修复**：为 B/D/E 30 份补 source_id 与 HTML 引用；A 6 份完成 claim spotcheck；D/E 逐篇修复 structural warn；之后再升级质量标签。
4. **来源故障**：openalex PARTIAL 917 与 draeger_official BLOCKED 1987 未恢复；philips_official/uspto_patents/news_* 等陈旧观测需区分上游无更新与解析失败；不宣称健康。
5. **去重/推荐**：事件级去重（非仅相同标题计数）与按研发领域/角色的展示排序仍是后续工作。

## 8. 交付物索引
- [BRAND-DATA-VERIFIED.md](BRAND-DATA-VERIFIED.md)：经核实品牌数据与口径
- [QUALITY-LABELS.md](QUALITY-LABELS.md)、[quality-labels.md](quality-labels.md)、[content-audit.md](content-audit.md)
- [flagship/A-ge-ultrasound.md](flagship/A-ge-ultrasound.md)、[flagship/B-surgical-energy.md](flagship/B-surgical-energy.md)、[flagship/C-patient-monitoring.md](flagship/C-patient-monitoring.md)
- 代码 PR：#1327（已合并 main `f80af240`，发布冻结中）
- 线上入口：https://medradar.icu/library/D01 、/library/A01 、/library/A02