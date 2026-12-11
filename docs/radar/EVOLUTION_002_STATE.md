# EVOLUTION-002 · 主动情报能力台账（R1–R4 基线）

**这份文件是给「下一个会话」看的。** 它记录五层主动性各自的**实测状态**、本轮系列做过的每一件可验证的事、
以及卡在哪。它不重复 `docs/DATA_STRATEGY.md`（战略）与 `KNOWN_ISSUES.md`（缺陷），只回答三个问题：
**现在有什么、缺什么、下一轮该做什么。**

写于 2026-12-11 05:00 CST，EVOLUTION-002 R4。

---

## 一、起点：仓库与生产不是一回事

| 层 | 文件说 | 生产实测（2026-12-11 04:20–05:00） |
| --- | --- | --- |
| 站点 | 9 页 → 200 | `/` `/radar` 200；`medradar-radar-web` active |
| 采集 | 「连续调度」 | `medradar-radar-scheduler` **failed 2 小时**（stop-sigterm 超时被杀后没再起来）→ 已恢复并 `enable` |
| 台账 | 「历史自洽」 | `ledger_integrity = FAIL`：542,605 行无父变更（见 R1）→ 已修，现 PASS |
| 观测 | 82,426 | 82,435（+9 来自 pubmed 一轮） |
| 变更 | 「60,857」 | **84,833**（修复后真实数；此前 626,629 的 86.6% 是伪历史） |
| 事件 | 1,938 | 1,938；类型 9 种，最新 `event_date` 2027-01-01（未来日期，未修） |
| 研究队列 | 「有 leases / 幂等上报」 | **表在代码里，生产库里一张都没有**（`research_task` / `research_node` 不存在） |
| Watchlist | 「可用」 | 表存在，**0 行** —— 没有任何研发方向在被跟踪 |
| 图谱 | 174,500 节点 / 152,180 边 | 一致；其中 **2,400 节点 + 204 边引用已不存在的观测**（append-only，不能删） |

## 二、五层主动性矩阵（实测优先，文档其次）

图例：**IMPLEMENTED** 代码在 · **CONNECTED** 生产跑过 · **OPERATIONAL** 连续跑且有产出 · **PARTIAL** ·
**NOT CONNECTED** 代码在但生产没跑 · **BLOCKED** 有明确外部原因 · **NOT IMPLEMENTED**

| 层 | 能力 | 状态 | 证据 / 缺口 |
| --- | --- | --- | --- |
| **L1** | 器械档案 16 问 | PARTIAL · OPERATIONAL | `/device?query=K263827` 200；`spec_counts` 51,572 行（覆盖 46%，2026-12-10 实测 23,706/40,731） |
| L1 | 前代链与反查 | OPERATIONAL | `k510_lineage` 54,518 边 / 26,185 台；前代带名率 **0.41%**（R60 终局测量，73% 前代无决定页） |
| L1 | 原始 PDF 链接 | OPERATIONAL | `pdf_link_check` 5,626 行：**82.0% 可达**，18% 是 FDA 从未公开 |
| L1 | 产品级专利 | PARTIAL | C1 公司级受让人 271 / 991 件；C2 文本命中做不到（`bulk_patent` 无摘要）；D 无法证实 |
| L1 | 产品级论文 | PARTIAL · 人工 | `paper_device_link` 105 行人工；自动关联三次失败已终止（语料不重叠） |
| **L2** | 观测采集（23 源） | OPERATIONAL | 82,435 观测；`source_state` 23 行 |
| L2 | 监管变化感知 | PARTIAL | openFDA 四路 ENABLED；**MAUDE 近期道 2,055 行**（2026-12-10 验证） |
| L2 | 文献感知 | **BLOCKED** | `openalex` 732 连败，全部 429「free daily budget 用尽，需 API key」；适配器**忽略 `Retry-After`**（R5 修） |
| L2 | 厂商站 | BLOCKED | `draeger_official` 567 连败（403 拒自动化）；`gehealthcare_official` 从未成功 |
| L2 | 事件抽取 | PARTIAL | 1,938 事件；专利+510(k) 占 711；D 网络（论文/临床）几乎不进事件表 |
| L2 | 延迟指标 | PARTIAL | `tools/ops/latency_report.py` 在；**未来日期未清**，口径已定义（`docs/DATA_STRATEGY.md` §6） |
| L2 | 漏报基准 | **NOT IMPLEMENTED** | 基准库未建立 → 「发现率」无法计算（只能报「发现了什么」） |
| **L3** | 研究队列（租约/去重/幂等） | **OPERATIONAL**（R6） | 生产库已建 `research_task` / `research_node` / `research_report`；20 条任务入队、5 条执行完毕 |
| L3 | 事件→自动研究 | **OPERATIONAL**（R7） | 30 天 319 条事件里 **195 条（61.1%）** 带提交号（188 个不同提交号），全部 `regulatory_approval` |
| L3 | 研究成果（九节三态） | **OPERATIONAL**（R7） | `research_report` 5 份：P010031（事实 6/缺口 6/证据 3）· P110028（4/6/3）· P170038（11/5/4）· P840001 · P250022 |
| L3 | 成果进产品页 | **OPERATIONAL**（R8） | `/research` 200（5 条记录互链）· `/research/P010031` 200（九节）· `/research/K999999` 404 带原因；第一版部署后仍 404，是 alpha 白名单没加，不是路由没注册 |
| L3 | 常驻研究循环 | PARTIAL | 现在靠 `research-run` 批跑；尚未进 systemd timer，跑不跑取决于谁调 |
| **L4** | 图谱投影 | OPERATIONAL | 174,500 节点 / 152,180 边；materialize 每批 400 观测、0 错误（R3 后） |
| L4 | 跨源语义关系等级 | PARTIAL | 边带 confirmation（confirmed/candidate）+ evidence_id；**无「已证实/候选/假设」三档在页面上的一屏呈现** |
| L4 | 专利↔论文↔临床↔审批链路 | **NOT IMPLEMENTED** | 只有单跳（document→company/product/topic），没有跨源链 |
| **L5** | Watchlist | NOT CONNECTED | `human.db.watchlist` **0 行**；过滤器只认供给端字段（scope/source/q…），不含研发方向 |
| L5 | 日报 | PARTIAL | `medradar-daily.timer` 07:00；最近一次成功 2026-12-10 07:00 |
| L5 | 按研发方向的情报推送 | **OPERATIONAL（R11/R12）** | 三个方向（患者监护 / 呼吸与麻醉 / 心血管介入）各带**公布词表**；`/watch` 与 `/watch/<key>` 上线；30 天窗口实测精度：监护 2/2、心血管 10/10（修正前 2/5、7/8） |
| L5 | 方向≠重要 | **BY DESIGN** | 页面不评分、不排序成「重要」；排序只用事件自身 importance 与日期，口径写在 `/watch` 页脚 |

## 三、R1–R7 做了什么（每轮一个可验证结果）

| 轮 | 问题 | 结论与改动 | 证据 |
| --- | --- | --- | --- |
| R1 | 台账自相矛盾 542,605 行 | 两套 `observation_id` 公式 + `INSERT OR IGNORE` 不看 `rowcount`；修写入端 + 迁移 1,357 行 + 删 1,086,710 行伪历史 | 生产：`ledger_integrity` FAIL→**PASS**；`/radar` 84,833 变更；`observation_mapping` 现在**每台观测都有**（82,509 行，0 台缺） |
| R2 | 记录被静默丢弃 | A→B→A 触发 `UNIQUE(observation_id, content_hash)`，异常吃掉整条记录；`records_failed` 仍为 0（它数的是抓取失败） | 生产 `last_cycle`：europepmc 3 条 + preprints 4 条 RECORD_ERROR/轮 |
| R3 | 图谱 20 条幂等冲突/轮 | evidence 幂等键只含 version id，观测换 id 后内容变、键不变 → append-only 存储永久拒绝；键改为 `evidence:{observation_id}:{version_id}` | 部署后 materialize 连续 11 批 **0 error**；遗留 2,400 节点 + 204 边引用旧 id（append-only 不能删，只能记账） |
| R4 | 五层到底做到哪一步 | 本文（实测矩阵） | 见 §二 |
| R5 | openalex 732 次连败 | 适配器不记 `retry-after: 13315`，调度器按「失败越多间隔越短」规则 **每 15 分钟**重试一次永不可能成功的请求；现在记录 `retry_after_at` 并按它延后，日志写明「deferred until T」 | 生产 openalex 直连实测 429 + `retry-after: 13315`、`x-ratelimit-remaining: 0` |
| R6 | 研究队列在生产不存在 | 队列代码有租约/去重/失败上限，却没有任何入口。建表 + `research-enqueue` / `research-run` / `research-audit` 三个命令 | 生产：20 条任务入队、5 条执行完成，`research_report` 5 份 |
| R8 | 研究成果没有页面 | 九节记录只在表里，`/research` 404。两个页面 + 一个原因码；部署后仍 404，**根因是 alpha 网关把未列入白名单的路径故意 404**（「隐形优于未授权」），把 `/research` 与 `/research/` 加进去才对 | `curl` 实测：列表 200 · 详情 200（5,012 B）· 未知提交号 404 带下一步 |
| R7 | 事件无法变成研究 | **可研究率 61.1%**：30 天 319 条事件里 195 条带提交号（188 个不同提交号）；九节三态记录首次落库 | P010031（事实 6/缺口 6/证据 3）· P110028（4/6/3）· P170038（11/5/4）· P840001 · P250022 |

| R9 | openalex 一轮花 12 个请求在同一个已被拒绝的预算上 | RATE_LIMITED + `Retry-After` → 整源停止，不再走下一个 scope；日志写明哪一条关的源 | 生产实测：05:08–05:22 每 scope 一行、共 12 行；R9 后同一运行只发一次 |

| R10 | 研究循环靠人手调 | `medradar-research.service/.timer`（30 分钟、oneshot、`MemoryMax=640M`、`ReadWritePaths` 只给台账目录）；队列自己的「无活跃节点不入队」规则被复用为节点心跳 | 生产：05:41:56 自动跑一轮，6 条新任务、4 份记录、1 秒；队列 DONE 9 / PENDING 17 |
| R11 | 没有「与我这个方向有关」的判断 | `specialties.py`：三个方向 + 公布词表 + 排除项；`radar specialty-digest` | 30 天 319 条事件：监护 5→2 条（精度 40%→100%）、心血管 8→10 条（75%→100%）、呼吸 2 条（口径未定）。见 `docs/radar/SPECIALTY_MATCHING.md` |
| R12 | 方向简报只有终端输出 | `/watch` 与 `/watch/<key>`；路由与 alpha 白名单同轮加 | `curl`：`/watch` 200 · `/watch/cardiovascular` 200（扫 48 命中 1）· `/watch/nope` 404 · `/research` 200 未受影响 |


| R13 | 每一份 PMA 研究记录都在说错话 | 参数提取只覆盖 510(k) 摘要（`spec_counts` 51,572 行**全部**是 K 号、0 个 P；24,461 行 47.4% 有带单位数值，共 231,515 条），而记录对 PMA 写的是「提取器还没有跑过它」——**假承诺** | 改为三种口径：PMA 无此通道（带实测数字）· K 号语料未覆盖 · K 号读过但没提取到。生产：P010031 → unknown + 数字；K231029 → present 337 条 |
| R14 | 研究记录没人找得到 | `/research/<subject>` 自 R8 存在却**没有入口**；`/device` 页尾插入「研究记录：事实/缺口/证据 + 链接」，插在 `</body>` 而不是 900 行深的 `device_dossier` 里 | 生产：`/device?query=P010031` 出现「事实 6 · 缺口 6 · 证据 3」；`K263827` 无记录则不显示；`/ /research /watch` 全 200 |
| R10′ | 定时器是否真的自己跑 | 等它自己到 06:11 —— **06:12:01 无人干预执行**：候选 6 条全部「已存在」（去重生效）、产出 4 份新记录 | `research_report` 9 → **13** · 队列 DONE 13 / PENDING 13 · 下一轮 06:42:01 |

| R15 | PMA 的研究记录对每一份都在说同一句假话 | 把 PMA 参数通道建起来，用测量回答「是抽取器不行还是数据不行」。实测 11 份已归档 SSED：**17 条参数**（P120003 9 · P160055 4 · P200020 3 · P230035 1，其余 7 份 0），对照 510(k) 的 9.5 条/台 | 结论：**抽取器没问题，是同步段落被截断到 1,200 字**，修法在主节点。`spec_counts` 现有 **11 行 P 号 / 17 条**；记录改为三态（有值 present 标注下界 / 0 值 absent / 无文档 unknown 且写明通道存在） |
| R16 | L3 是否活着只能靠 SSH 判断 | `/ops` 加「研究循环（L3）」块：记录数、最新时间、平均事实/缺口、到 `/research` 与 `/watch` 的入口；插在 `</body>` 而不动 11 参数的 `ops_page()` | 生产 `/ops`：**已生成 13 份 · 平均 事实 5.2 / 缺口 5.9**；`/ops` 与 `/` 均 200 |

| R17 | `human.db.watchlist` 一直是 0 行 | 原因在 `_clean_filter`：只认供给端字段（scope/source/q…），没有「我的方向」这个键。加 `specialty`：`ledger.feed(search_any=…)` 做 OR，保存时校验、读取时 400，词表与 `/watch` 同一份 | 生产：三条订阅落库（**患者监护 181 · 呼吸与麻醉 24 · 心血管介入 7**，全语料粗匹配、未做窗口与精度核）；`specialty=cardiovascular` total 7；拼错的键 HTTP **400** 而不是返回全量 |

| R18 | 台账被锁被记成「源坏了」；且 #434 悄悄回退了 R727 | ① `is_ledger_busy` 进 `ledger.py`，scope 循环在分类前先判断：不写失败行、run 落 DEFERRED（真损坏如 `no such table` 仍是失败）；② `git show ce3e166a` 证明我的 #434（基于 #428 之前的旧点、且自带旧 `adapter.py`）把 R727 覆盖掉了，已恢复 | 发布包内 `rate_limited_until` ×4、`is_ledger_busy` ×2；46 条 adapter/scheduler 用例同跑通过；`DEPLOYED_SHA=9507bbbe` |

| R19 | 我以为发现是一条漏斗 | 建 	ools/ops/discovery_funnel.py 量三层，结果**推翻了工具自己的前提**：放行 0 条的来源出了最多事件（专利 0/401、usaspending 0/304）→ 准入管的是**观测流**，事件是另一条路径。工具改为两条路径分列且禁止相除 | 30 天：观测 93,599 / 放行 50,264 / 事件 1,400；默认 feed total 321（前 30 条 ~87% 文献），事件页专利 401·510(k) 310·采购 304·PMA 221·召回 106 → **两个世界互不可见**，见 docs/radar/DISCOVERY_FUNNEL.md |

| R20 | 「我们看得见外面的世界吗」从来没量过 | 10 条外部已知事件（C 级样本，已声明未核一手）做漏报基准 v0：第一版 0/10 是**我的查询错**（用了 first_observed_at 这个摄入时钟），改正后**关键词命中 8/10、同一事件只有 1/10**——其余 7 条是同公司同类的**更晚的另一件事**（620G≠780G、INTUITY≠PASCAL…） | 工具改为输出世界日期；docs/radar/RECALL_BASELINE_V0_RESULT.md 记三层结论；时延列当前无意义（全为回填） |

| R21 | 第一屏该给读者什么（R19 遗留） | **Founder 决定：两栏并列**，已上线 `medradar/radar/front.py` + `GET /api/radar/events`；服务端渲染外壳、两栏各自失败、零外部资源、窗口写在数字旁 | `https://medradar.icu/` 200 · 约 55 ms · 两栏 + 骨架 + module 脚本 |
| R22 | 右栏写「近 24 小时」却按世界日期过滤 | 实测 24h 内**发现 16 条**、世界日期落在窗口内只有 **3 条**——13 条今天发现的被藏了。加 `basis=detected\|event`，每条同时输出两个时钟与 `date_in_future` | 右栏可见条数 **3 → 34**（同一份数据）；2027 合同起始日显示为「生效 2027-01-01」+「发现于 12-10」 |
| R23 | 首屏页眉九个数挤一行 | 收敛到 4–5 个可行动数字（设备注册 · 观测 · 事件 · 研究记录 · 批文语料），固定顺序，刷新时间不再挂在尾分隔符上 | 生产页眉单行可读 |
| R24 | 两个隐性缺陷 | ① `layout(scripts=…)` 把 module 二次包裹成 `</script></script>`；② 文献栏用了**我编的字段名**（`url`/`published_at`），实际是 `source_url`/`source_published_at` → 会出现「有条目无链接无日期」 | 两处都改，加字段契约测试（11 条前端测试） |

| R25 | 事件能不能指向它说的那条记录？ | 三次测量才问对：15.8% → 63.0% → **93.4%**（1,827/1,956）。前两次是我的词表里没有来源真正写入的键。身份搬进纯标准库 `identity.py`，`/api/radar/events` 回 `identity{kind,value,url}`，首屏加身份 chip | 覆盖率工具可复跑；`P230040` 一次查出 5 条；MAUDE/召回/510(k)/PMA 各有登记处链接 |
| R26 | L4 跨源关联有多少条边？ | 身份桶 1,467 · 含 >1 条 55 · **跨来源 2 条，而那 2 条是重复**→真实边数 **0**。同时量到标题不唯一 45 组/98 条（5.0%），24 组在 sec_edgar 内部 | 加 `identity=` 过滤与 `title_collisions`；`docs/radar/CROSS_SOURCE_BASELINE.md` |
| R27 | 事件行的标题与实体是否一致？ | **8 条（0.4%）不一致**：5 条 SEC（标题是「某大学获 NIH 资助」，实体是 AxoGen/BD/DarioHealth/Sensus）、3 条 RSS 配对错位。指纹：5 条 SEC 的 `updated_at` 全晚于 `first_detected_at`——结构化改写实体却没同步标题/id | `tools/ops/event_integrity.py`（保守判据：主体词覆盖标题 ≥60%）；8 个 id 落在 `docs/radar/EVENT_INTEGRITY.md` |

| R35 | 哪个源还在供货？ | 事件表只有七天历史，改看 `observation`（82,839 行）：22 个源里 **SILENT 2 / SLOW 8 / SUPPLYING 11**。判据按源自身节奏（中位间隔），不按固定 48h。第一版给「没有节奏」的源 `silent_after=None`，导致**知道得越少越安全**（`draeger_official` 静默 24 天只报 SLOW） | `tools/ops/source_throughput.py`；`docs/radar/SOURCE_THROUGHPUT.md` |
| R36 | 静默源该不该报警？ | 声明表因证据**缩短**：Philips 实测 `ENABLED / 0 失败 / 最近成功 12-10`，只是站点没新内容 → 撤回豁免，新增 `UPSTREAM-QUIET` 类别；Draeger `BLOCKED / 567 失败 / 403` 保留豁免。健康检查三态：未声明 SILENT→FAIL，已声明→WARN，UPSTREAM-QUIET→不算失败 | `medradar/radar/throughput.py`（判据唯一来源）+ `health.source_throughput`；`MIN_DAYS_FOR_CADENCE=4` 修掉「批量装载被当成高频节奏」 |
| R37 | DEGRADED 是谁拉低的？ | 六个检查并列，`reasons` 把 WARN MINOR 和 WARN MAJOR 混在一起。加 `verdict.drivers`（只列真正决定判定的）+ `verdict.because`（一行话），并**按层归属**：第一版把全局 because 抄进 product 层，产品行显示的是 pipeline 的两个检查 | 生产实测：`pipeline DEGRADED <- critical_sources=WARN(MAJOR), watermark_legal=WARN(MAJOR)`；`product <- 继承自 pipeline` |

**共 68 个 commit / 30 个 PR（#420 #421 #423 #424 #425 #426 #428 #431 #432 #434 #435 #436 #438 #440 #441 #444 #447 #451 #453 #455 #456 #458 #460 #461 #464 #469 #471 #472 #474 #477 #479 #481 #482 #484 #486 #489 #491 + 文档），每个 PR 带测量与测试。**

### 十轮回顾（goal round 11-20）

**动的数**（生产实测，可复跑）：

| 数 | 第 10 轮 | 现在 | 怎么变的 |
| --- | --- | --- | --- |
| 发现时延（live 中位） | 未量对（用错时钟，17.8h） | **1.04h**（p90 31.0h，34 条） | R29 换披露时钟，R30 修时区，R31 上页面 |
| 负时延（时钟 bug） | 未发现 | **4 条已定位**（hkex/prnews，UTC+8 当 UTC） | R30 修写入端；历史 4 条保留不改 |
| 事件完整性 | 8 条坏行（0.4%） | **8 条**，但写入端已拦（R28），改写器拒绝洗白 | 不再新增，存量待人工处置 |
| MAUDE 上游滞后 | 18 天（未知） | **0 天** | R32 加 `sort=date_received:desc` |
| 事件总数 | 1,956 | **1,999** | R32 补 15 条 MAUDE + 常规发现 |
| 身份覆盖率 | 93.4% | **93.5%**（1,870/1,999） | 随事件增长 |
| 健康检查项 | 6 | **7**（＋upstream_lag、source_throughput=8 项中 2 项新增） | R34/R36 |
| 巡检可读性 | 「DEGRADED」六检查并列 | **`because` 一行归因，按层** | R37 |
| 源静默可见性 | 无 | **22 源分级 + 2 类静默区分** | R35/R36 |

**没动的数（如实说）**：`spec_counts` 51,583 行、PMA 参数仍只有 11 台设备的 17 个；研究记录 26 份（十轮没增加，
因为 L3 的输入队列空了）；`sources_blocked` **2 个**（`draeger_official` 403、`gehealthcare_official` 从未跑通）；
`gehealthcare_official` 仍未进 `KNOWN_SILENT`——它没有观测行，所以产出速率表里根本不出现，**这类「从未跑通」的源
是下一个盲区**。

**这十轮犯的错（都已进测试/文档）**：改 `pages.py` 用了不存在的 `service.paths.radar`（守卫吞异常，卡片静默消失）;
时区修复后读者用 naive 减 aware 又崩一次（同一个坑两侧各踩一遍）；`silent_after=None` 让最不熟的源最安全；
`source_state` 查询失败被当成「观测表读不了」直接返回；Philips 的豁免声明**没有证据**却被写进表里（已撤回）；
`gh pr create` 的正文引号被 shell 吃掉两次。

### 十轮回顾（goal round 1-10）

**动的数**（都是生产实测，可复跑）：

| 数 | 起点 | 现在 | 怎么变的 |
| --- | --- | --- | --- |
| 首屏事件可见条数 | 3（误按世界日期过滤） | **34** | R22 口径修正，同一份数据 |
| 事件身份覆盖率 | 未量（我先后量成 15.8%/63.0%） | **93.4%** | R25 把词表对齐来源 |
| 事件完整性 | 未量 | **8 条坏行 / 0.4%**，已列 id | R27 审计 |
| 跨源边数 | 未量 | **0**（那 2 条是重复） | R26 基线 |
| 研究记录 | 13 | **26** | L3 循环 + 30 分钟定时器 |
| 台账锁误判 | 每轮误记失败 | **DEFERRED，不记源失败** | R18 |
| 默认流构成 | ~87% 文献 | **两栏并列**（文献 / 事件） | Founder 决定 + R21-R24 |

**没动的数**（要如实说）：spec_counts 51,583 行（PMA 仍只有 11 台设备的 17 个参数，卡在 1,200 字快照截断）；
OpenAlex 仍未解决（757 连续失败已按名停掉源）；Dräger/GE 厂商站仍是 567 次 403；`sources_live` 21。

**十轮里我犯的错，都进了测试或文档**：一次把模块级代码插进 `build_router`（路由静默消失，404 而非 503 抓到）、
一次 `IDENTITY_KEYS` 当字符串列表用（上线报 0/1,956）、一次 `stash pop` 弹了别的分支的旧 stash、
一次 module 脚本被 `layout(scripts=…)` 二次包裹、一次改了 `home()` 的慢分支却漏了快分支（线上仍是旧首页）、
两次用错字段名（`url`/`published_at`、`source_url`）、一次把「放行 0 条却出最多事件」当成漏斗。

### 一条分支卫生的教训（R18 现场，代价是线上的一个已修 bug 复活）

`#434` 的 squash 里带着 `medradar/radar/adapter.py` 的**旧副本**：那条分支从 #428 合并**之前**的点分出，
自己又改了 `adapter.py`，于是合并时把 R727（rate limit 关掉整个源）覆盖回旧版。
结果是「已修的 bug 在线上复活」——从 06:48 的部署起，openalex 又每轮打 12 个请求。

**检测器本来就有**（`tests/test_a_rate_limit_closes_the_source_not_the_scope.py` 在合并后的树上直接失败）。
所以教训不是「写测试」，而是：**改完先按 main 合并后的结果跑一遍全套测试再合并**；
以及**分支不要带自己没改过的文件副本**（`git checkout origin/main -- <file>` 会把它变成一次隐式回退）。


### 第二次被部署盖掉（R17 现场）

06:48:12 又一次自动部署（SHA `6bbc6176`，早于 #444 合并）把 `api.py`/`ledger.py` 换回旧版，
于是 `specialty` 过滤在**合并之后仍然失效**：三条订阅的计数全部变成 321（= 全量），拼错的键返回 200。

处置：从 main（`fb12c6de`）重投三个文件并 `deploy_stamp.py`，实测恢复：181 / 24 / 7、total 7、拼错 400。

**这条要当成流程而不是事故**：本仓库的自动部署从 main 出发，谁先部署谁决定线上内容。所以
**合并完成后必须自己再部署一次并写戳记**，否则「PR 已合并」与「线上有这个功能」是两件事——
R8 与 R17 各踩了一次，同一个原因。


### 一条必须写下来的部署事实（R8 现场踩到）

05:27:06 另一个会话的自动部署（SHA `db34e4af`）**整棵覆盖**了 release 树，把已经上线的
`pages.py` / `alpha_gate.py` 换回 03:46 / 12-07 的版本——`/research` 又从 200 变回 404。
**代码在 main 里不等于线上有它**：`deploy_history.jsonl` 是唯一能回答「现在跑的是哪个提交」的东西。
处置：从 main 重新投放这几个模块并 `deploy_stamp.py --sha a2111a04`，`/research` 恢复 200。
**下一次会话注意**：手投放之后一定要写戳记，并且**先 `git fetch` 看 main 有没有被别的会话推过**。

**本系列为自审（无独立子智能体交叉复核）。**

### R7 现场样本（P010031 · Medtronic CRT-D）

```
[present] 身份        P010031 · Medtronic Cardiac Rhythm Disease Management · CONCERTO/INSYNC SENTRY/…
[unknown] 监管依据    既没有 pdf_link_check 行，也没有已归档正文；无法判断是「未核」还是「未公开」
[unknown] 技术参数    spec_counts 里没有这个提交号的行——提取器还没跑过它，不是「这台器械没有参数」
[absent ] 前代与后来者 本批文没有声称前代（台账里无行，不等于事实没有）
[absent ] 失效与召回   product_code NIK 在 MAUDE 索引里 0 行
[absent ] 专利        我们的专利语料不覆盖该受让人（语料集中在脊柱/骨科）——不是这家公司没有专利
[absent ] 论文        人工关联表里没有该品牌/企业；自动关联已证明不可行（语料不重叠）
[present] 情报事件    2026-11-11 [regulatory_approval] Medtronic … 获 PMA 批准 P010031/S935
[present] 待答问题    1. 监管依据：…
```

**这一份记录的价值不在「写得好」，而在它把「不知道」写成了可执行的缺口。**
六节 `absent/unknown` 每一条都指得出表和列，下一轮就能按缺口去补数据，而不是重新猜。

## 四、下一轮优先级（按产品价值，不按工程量）

1. **R15 · 简报要能送到人手里**：`/watch/<key>` 有了，但没人会每天来点它。把方向简报接进每日投递
   链路，并明确「本周期无重要变化」的空态。**这才是 L5 的最后一步。**
2. **R16 · watchlist 真的按方向过滤**：`human.db.watchlist` 仍是 0 行，因为过滤器不认方向；
   给 `_clean_filter` 加 `specialty` 并让 feed 真的执行它，再落三行真实订阅。
3. **R17 · 调度器抗锁**：一次 1m52s 的修复事务让 `openalex` 直接 `adapter crashed: database is locked`；
   单写者契约有 `PipelineLock`，但调度器与 CLI 都没用。
4. **R18 · 漏报基准 v0**：10 条真实历史事件（波科两笔 + 8 条），只量「发现/未发现」，不量准确率。
5. **R19 · PMA 参数提取通道**：`fda_document` 已有 14 份 PMA SSED（31–72 页、已解出文字），
   而 `spec_counts` 只有 K 号。把这条通道接上，能直接补上「参数」这一节的系统性空白。

### 需要 Founder 决定的两件事

1. **OpenAlex API key**：没有 key 时共享 IP 每日预算是 0、每天 0 点重置。现在系统会诚实延后，
   但文献网络仍缺这一路（另有 crossref / europepmc / pubmed / preprints / nih_reporter 在跑）。
2. **Draeger / GE HealthCare 厂商站**：分别 567 次 403、从未成功。是放弃这一路，还是走「人工订阅 + 落库」？

## 五、纪律（本系列自我约束）

* 每个数字都要能指到一次查询或一次测量；查不到写查不到。
* 不改 Founder 定的战略（主动 > 被动；证据 > 覆盖；诚实空态 > 凑数）。
* 不重建其他 Agent 负责的系统（多节点、Orca、MCP 传输、部署）。
* 代码一律在独立 worktree 改；共享克隆 `D:/DEPPSKK/medradar` **不可信**（R1 曾在那里丢掉 8 处未提交修改）。

