> **ROLE 更正（2026-12-19 Founder FLAGSHIP-002 指令）**：本文件为历史记录；文中“ROLE 02”作为技术整合/唯一生产发布负责人的称谓已过时。当前角色：ROLE 01 产业深度，ROLE 02 工程建设/研究引擎/数据，ROLE 03 技术整合/前端/唯一常规生产发布。生产发布由 ROLE 03 统一负责。详见 docs/flagship-002/ROLE-ALIGNMENT.md。

# SHOWCASE-001 · CONTROL CENTER（最终状态）

> 对外会面：北京时间 2026-12-23。本文件是 SHOWCASE-001 专项的公共协作事实源，由 ROLE 02（技术整合 / 产品前端 / 唯一常规生产发布负责人）维护。不得写入私密服务器、凭据或令牌。

## 1. 当前基线（2026-12-19 03:45 CST）

- **生产网站**：https://medradar.icu
- **生产运行版本**：0b702bb3aa432a08a2a8207207a501dfbea32bb1（已含全部代码改动）
- **生产回滚基线**：7bb3706cb34c0bc74bd1de0ebca10ff12acabbdf
- **主分支**：本文件与 INTEGRATION-REPORT.md 的文档提交合并后的 main；运行时代码与生产一致（本 docs 提交不改代码）。
- **生产内容**：36 份深度研究报告（A01–A06、B01–B10、D01–D10、E01–E10）；研究中心旗舰卡、方向 tabs、产品与企业目录、混合查询发现页、品牌 404 均已上线。
- **发布状态**：发布冻结已生效；仅 ROLE 02 通过 MEDRADAR_SHOWCASE_RELEASE=1 统一发布；其他 Agent 不直接部署。
- **生产验收**：核心路由逐项 200；90 组页面×宽度真实浏览器渲染 0 页面级横向溢出；三条旗舰路线全部通过。
- **历史研究**：A07–A10 / C01–C10 补研任务已暂停并保存恢复点；不删除任何既有内容。

## 2. 角色与最终交付

| 角色 | 负责范围 | 最终交付 |
|---|---|---|
| **ROLE 02（本次整合）** | 全局导航、公共样式、路由注册、PR 审查、浏览器验收、统一部署与回滚、最终报告 | PR #1328、#1333、#1344、#1347、#1350、#1352、#1353、#1355；INTEGRATION-REPORT.md；5 次生产发布 |
| 工程建设（DeepSeek Agent 1） | 生产稳定性、性能、部署冻结、预热、验收探针 | #1326（部署冻结 + warm routes）、#1330（acceptance probe）、#1334/#1345（冻结后验收状态与路由） — 均已合并 |
| 产业深度（DeepSeek Agent 2 / PROMETHEUS） | 情报质量、旗舰案例、内容与证据审计 | #1327（relevance gate 初版）、#1331（内容状态/品牌数据核实/旗舰 A/B/C） — 已合并；#1327 的边界误判由 #1350 修正 |
| Kimi 01（GitHub/README） | README / 品牌文档 | 窗口内无独立 PR；ROLE 02 接管并通过 #1352 完成 README 品牌统一 |
| Kimi 02（宣传首页模块） | 对外宣传首页模块 | 窗口内无独立 PR；ROLE 02 已在现有首页上完成品牌定位、搜索、三条旗舰路线（#1333/#1344） |
| Kimi 03（独立 UX 审计） | 独立审计 Issue / 报告 | PR #1357 独立 QA NO-GO 报告与回归脚本（仍 open，CI licence 未过）；Issue #1332/#1335/#1339 等 |
| Kimi 04（研究中心阅读体验） | 研究中心与报告阅读 | PR #1354 专业研究出版体验，已合并部署（编辑式首页、阅读增强、移动目录/图表/进度、无 JS 降级）；临时 tabs/旗舰卡已替换 |

> 公共协作以 GitHub PR/Issue 与本文件为准。所有 PR 使用共享账号 ChazY11，角色依据 PR 内容与分工判定。Kimi 01–04 未交付项已由 ROLE 02 记录并在必要时接管，未无限等待。

## 3. 文件所有权（已执行）

- ROLE 02：medradar/radar/pages.py、theme.py 覆盖层（showcase_theme.py）、showcase_pages.py、front.py 公共首页布局、library_pages.py、alpha_gate.py 路由/404、README.md、docs/showcase-001/CONTROL.md 与 INTEGRATION-REPORT.md。
- 工程建设：tools/deploy_release.sh、tools/warm_pages.py、tools/showcase_acceptance.py、tests/test_showcase_*、docs/showcase-001/ENGINEERING-STATUS.md（已脱敏）。
- 产业深度：event_focus.py 初版、docs/showcase-001/BRAND-DATA-VERIFIED.md、CONTENT-STATUS.md、flagship/A|B|C、quality-labels 文档。
- 不删除/放宽测试、不 force-push、不私推 main、不覆盖他人未合并改动。

## 4. PR 整合清单

| PR | 标题 | 状态 / 合并 SHA |
|---|---|---|
| #1326 | fix(showcase): freeze concurrent deploys and warm core demo routes | MERGED df729609 |
| #1327 | fix(showcase): rank generic newswire by device relevance on front page | MERGED f80af240 |
| #1328 | docs(showcase): establish SHOWCASE-001 coordination control center | MERGED e007cfb9 |
| #1330 | feat(showcase): acceptance probe + production status report | MERGED 9ce0242b |
| #1331 | docs(showcase): content status, verified brand data, flagship cases and report audit | MERGED 3958780e |
| #1333 | feat(showcase): unify global frontend shell, nav and product front door | MERGED 965cd59d |
| #1334 | docs(showcase): final post-freeze status and acceptance verification | MERGED 2e0bbdc4 |
| #1344 | feat(showcase): integrate brand positioning and flagship routes into live homepage | MERGED 6267f39b |
| #1345 | docs(showcase): verify 965cd59d and extend acceptance routes | MERGED 126d1506 |
| #1347 | docs(showcase): redact server addresses from public engineering status | MERGED e4daeac1 |
| #1350 | fix(showcase): tighten relevance gate and polish front/research UI | MERGED f8c1a360 |
| #1352 | docs(readme): align GitHub positioning with MedRadar product truth | MERGED 8a896b15 |
| #1353 | feat(showcase): branded 404 page and regulatory-approval lead ranking | MERGED 5d744c68 |
| #1355 | fix(showcase): keep exactly one content-type header on branded 404 | MERGED b41ac85d |

## 5. P0 / P1 状态

### 已解决

- P0-1 首页定位不清晰 → 首页首屏品牌定位、目标用户、数据/证据范围、搜索与三路线；原每日情报两栏保留。
- P0-2 手机端横向溢出/目录/表格/按钮 → 移动端两行 header、44px 触控目标、TOC/表格响应式；90 组宽度审计 0 页面溢出。
- P0-3 链接无有效结果/反馈 → 无 href="#" 空链；/directory、/discover、品牌 404；搜索混合查询保留双上下文。
- P0-4 研究中心被埋藏 → 一级导航；首页三路线与旗舰卡；研究中心 tabs/旗舰报告。
- P0-5 三条旗舰路线 → A（D01 GE 超声 → FDA 证据）、B（美敦力 吻合器 → 企业+品类→ Signia/K160176 证据与缺口）、C（Mindray vs Philips 对比）全部 200 实测。
- P1-1 GitHub 与官网定位冲突 → README 顶部统一品牌与真实入口。
- P1-2 首页和 API 的行业相关性 → focus 字段、完整标题边界、首页首条为真实 regulatory_approval；PADCEV/EVS 等 off_topic。
- P1-3 研究中心/研究记录/深度报道概念区分 → 导航层级、首页卡片与研究中心说明。
- P1-4 部署并发覆盖 → #1326 冻结守卫 + ROLE 02 单一发布。

### 仍未完成 / 已知缺口

- A07–A10 与 C01–C10 共 14 份深度研究报告尚未补研（原 HERMES 目标暂停）。
- Kimi 02/04 独立前端交付、Kimi 03 独立 UX 审计没有到达；当前由 ROLE 02 自审，独立第三方审计仍缺。
- 实体 iPhone 17 Pro Max / Safari / 微信浏览器未实测（目前为 Chromium/CDP 设备模拟）。
- Signia K160176 公开 510(k) 摘要无带单位规格 → 页面如实显示 0 条规格；数据源限制。
- 部分旧 PR 与 Issue（#1060 等）仍未全面处理；首页实时数据会随采集变化。
- 批量链接探测在 80 个链接内通过；继续高频探测触发 429 公共限流（非死链）。

## 6. 统一设计规范（已落地）

- 品牌：MedRadar / Medical Device Intelligence / 医疗器械技术情报平台。
- 目标用户：医疗器械研发、产品经理、战略与竞争情报团队、企业管理者。
- 气质：Palantir 的企业级克制 + Perplexity 的检索清晰 + Nature 的证据严谨 + Bloomberg 的信息密度；原创、克制、可信、现代。
- 色彩：纸色底（深墨绿文字）+ 单一深墨绿强调 + 语义 ok/warn/bad；深色模式保留。
- 字体：Segoe UI / PingFang SC / Hiragino Sans GB / Microsoft YaHei / system-ui；数字 tabular-nums；正文 15.5px / 1.68。
- 组件：4–6px 圆角、细边框优先、按钮 42–52px 高、触控 ≥44px、卡片低阴影；禁止大面积渐变、玻璃拟态、堆叠装饰卡、假图表。
- 布局：桌面 wrap 最大 1220px；1440/1920 居中；平板 768/1024；手机 320/375/390/393/414/430。
- 导航：桌面一级 首页 / 每日情报 / 研究中心 / 产品与企业 / 更多；手机两行 header，更多为下拉面板；所有 target ≥44px。
- 页面：首页（品牌+搜索+三路线+今日首条+今日两栏+研究入口）；研究中心（tabs + 旗舰卡 + 筛选 + 报告列表）；报告页（TOC 双列移动紧凑可滚动、PDF、来源）；目录/发现页；品牌 404。
- 空状态/错误：明确原因、下一步入口；404 返回首页/搜索/研究中心/产品与企业/每日情报。

## 7. 发布与回滚

- **最终生产代码版本**：0b702bb3aa432a08a2a8207207a501dfbea32bb1（已部署并验证）。
- **发布流程**：分支 → PR → CI 15 项全绿 → ROLE 02 审查 → squash 合并 → 单一部署（MEDRADAR_SHOWCASE_RELEASE=1）→ 线上复验 → 冻结。
- **回滚基线**：7bb3706cb34c0bc74bd1de0ebca10ff12acabbdf。
- **回滚触发**：核心路由 5xx / 首页或研究中心 P0 / 严重横向溢出 / 关键数据回归。
- **回滚执行**：ROLE 02 通过现有部署工具的回滚路径按 deploy_history 恢复基线，随后复验 /、/daily、/library、/library/D01、/directory、/discover、/company?q=Medtronic、/compare?q=Mindray,Philips；记录回滚原因与时间。
- **生产冻结**：未经 ROLE 02 判断必要，不再持续发布无关改动。

## 8. 验收标准与结果

- 三条旗舰路线（A/B/C）在桌面与 390px 真浏览器可走通 → 通过（见 INTEGRATION-REPORT.md 第 5 节）。
- 90 组页面×视口（9 页面 × 10 宽度）→ 页面级横向溢出 0。
- 视觉统一、信息层级、品牌定位、搜索/结果/空状态 → 已实现并截图留证。
- CI 全绿、不删/不放宽测试、不伪造数据、不暴露服务器信息 → 已满足（#1355 15 项全绿；server IP 已脱敏）。
- 详细报告：docs/showcase-001/INTEGRATION-REPORT.md；截图：docs/showcase-001/screenshots/。

## 9. 公共协作

- 协调 Issue：#1329。
- 所有后续变更请提交 PR 并在 PR 中写明范围、依赖、测试、截图与风险；公共导航/样式/路由由 ROLE 02 统一合并。
- 公共文件不得包含服务器地址、凭据、令牌或内部人员私密信息。


## 10. 夜间追加整合（12:45 CST）

- 生产版本更新：0b702bb3aa432a08a2a8207207a501dfbea32bb1。
- 新增合并：#1354（Kimi 04 研究中心）、#1362（ROLE 02：DI 链接/企业对比/README 链接/Pages CTA）、#1363（回填 source_id）、#1358/#1360/#1361/#1364–#1369（采集、通稿过滤、Infinity 消歧、FDA URL 修复等）。
- 已修复并上线：DI 二次转义、企业对比单法人/集团口径与每法人平摊值、README 三语静态文档 404 链接、GitHub Pages 正式产品 CTA、Infinity 多候选消歧、Silk 论文不再误配、首页 feed 排除 off-topic。
- 独立 QA（Kimi 03，PR #1357）结论仍为 NO-GO；保留的 P0/P1：P200029 论文错配、K213799 血缘、LigaSure 映射、运维自检失败与动态入口、真实 iPhone/Safari/微信未测。详见 INTEGRATION-REPORT.md 第 12 节。
- 最终冻结：由 ROLE 02 统一发布；回滚基线仍为 7bb3706c。
