> **ROLE 更正（2026-12-19 Founder FLAGSHIP-002 指令）**：本文件为历史记录；文中“ROLE 02”作为技术整合/唯一生产发布负责人的称谓已过时。当前角色：ROLE 01 产业深度，ROLE 02 工程建设/研究引擎/数据，ROLE 03 技术整合/前端/唯一常规生产发布。生产发布由 ROLE 03 统一负责。详见 docs/flagship-002/ROLE-ALIGNMENT.md。

# SHOWCASE-001 · 整合与验收报告（ROLE 02）

**报告时间**：2026-12-19 03:45 CST（北京时间）  
**负责人**：ROLE 02 · 技术整合 / 产品前端 / 唯一常规生产发布负责人  
**对外会面目标日**：2026-12-23  
**生产网站**：https://medradar.icu

## 1. 当前生产版本

- **生产运行版本（已含全部代码改动）**：0b702bb3aa432a08a2a8207207a501dfbea32bb1
- **生产内容**：研究中心 36 份深度研究报告在线（A01–A06、B01–B10、D01–D10、E01–E10），首页、每日情报、研究中心、产品与企业、公司对比等路由 200。
- **生产回滚基线**：7bb3706cb34c0bc74bd1de0ebca10ff12acabbdf（36 份内容、基础导航与首页验证可用）。
- **发布方式**：单一发布负责人；使用现有 deploy_release.sh；SHOWCASE-001 发布冻结文件生效，仅统一发布时显式放行；每次部署保留部署历史，可回滚。
- **说明**：本报告与 CONTROL.md 的最终 docs 提交只更新文档，不改变生产运行代码；最新完整 main 以 GitHub 为准。

## 2. 已解决的问题

### P0 / 核心体验

1. **首页说不清 MedRadar 是什么**：首页首屏现明确呈现 — Medical Device Intelligence · 医疗器械技术情报平台、目标用户、数据与证据范围、开始检索入口；保留“今日变化”实时情报与原有每日情报/文献两栏。
2. **研究中心被埋藏**：一级导航调整为 首页 / 每日情报 / 研究中心 / 产品与企业 / 更多；研究中心成为主入口；首页、搜索、研究报告互相可达。
3. **手机端观感与横向溢出**：重写全局移动端 header（两行、触控目标 ≥44px）；修复 D01 报告在 320px 的目录双列溢出、公司对比 768px 表格溢出；报告目录在手机端改为紧凑可滚动；表格在 ≤900px 内可横向滚动；页面级 90 项视口×页面组合检查 0 横向溢出（9 个页面 × 10 个宽度）。
4. **链接没有有效结果**：核心页面无 href="#"、空 href 或 javascript: 链接；新增 /directory 产品与企业入口；新增 /discover 保留“企业 + 产品品类”双上下文的混合查询路由；新增品牌化 404 页面（仍返回 HTTP 404，带搜索与返回入口）。
5. **首页首条被无关通稿占据**：修复通稿相关性分类（完整 PADCEV 标题里的 Surgery 不再误判；hip 不再匹配 partnership；移除通用 clinical 词作为器械信号）；首页首条排序将 regulatory_approval 纳入产品事件；将 procurement_award 排在 device safety 之后。当前生产首条为真实医疗器械注册公告（宜安科技），PADCEV 已为 off_topic。
6. **视觉不统一**：新增 SHOWCASE 覆盖样式层，统一纸色/深墨绿、细边框、圆角 6px、字体与数字、按钮/输入/卡片/表格/页脚；保留原有类名契约，无框架迁移。
7. **研究中心核心价值可见度**：研究中心顶部增加方向 tabs 与旗舰报告卡（D01 GE Voluson、A01 CARESCAPE、B04 Medtronic PulseSelect、E01 并购地图），首屏即可进入旗舰报告。
8. **GitHub 与官网定位冲突**：README 顶部改写为 MedRadar / Medical Device Intelligence / 医疗器械技术情报平台，加入三条 5 分钟路线与真实入口，移除旧 banner/过期数字；保留原技术章节。
9. **生产并发部署制造 502**：合并工程侧发布冻结守卫与核心路由预热（PR #1326），ROLE 02 统一发布，降低并发重启风险。

### P1 / 体验与内容

- 检索占位示例与真实能力对齐；美敦力吻合器查询路由到企业 + FDA 产品码（GAG/GDW）而非丢弃品类。
- API 事件新增 focus 字段（core/off_topic），首页与服务端兜底均优先 core。
- 服务器地址已从公共工程状态文档中移除，避免在公开仓库暴露内部网络信息。

## 3. 各 Agent 真实交付情况

| 角色 | 实际交付 | 状态 |
|---|---|---|
| **ROLE 02（本次）** | 控制中心 PR #1328；前端统一层/导航/首页/研究中心/目录/发现页 PR #1333；真实首页整合 PR #1344；公共文档脱敏 PR #1347；相关性修复与体验打磨 PR #1350；README 品牌 PR #1352；品牌 404 与 regulatory_approval 排序 PR #1353；404 content-type 修正 PR #1355；5 次生产发布与多宽度真实浏览器验收 | 已合并并上线；文档与部署记录已更新 |
| **DeepSeek 工程建设** | PR #1326 部署冻结守卫 + warm_pages 核心路由预热；PR #1330 acceptance probe 与生产状态报告；PR #1334、#1345 冻结后状态与验收路由扩展；工程文档 | 均已合并；README 中品牌冲突已由 ROLE 02 接管修正 |
| **DeepSeek 产业深度（PROMETHEUS）** | PR #1327 首页通稿 relevance gate 初版（event_focus + API focus + 前端排序）；PR #1331 内容状态、品牌数据核实、质量标签与旗舰案例 A/B/C 文档 | 已合并；其 #1327 初版在完整生产标题下存在 Surgery/partnership 误判，已由 #1350 修正并补测试 |
| **Kimi 01（GitHub/README）** | 窗口期内无独立 PR 交付 | 缺口；ROLE 02 已接管并交付 README 品牌统一（#1352） |
| **Kimi 02（宣传首页模块）** | 窗口期内无独立 PR 交付 | 缺口；ROLE 02 已在现有稳定首页上交付品牌定位、搜索与三条旗舰路线（#1333/#1344） |
| **Kimi 03（独立 UX 审计）** | PR #1357 独立产品验收与浏览器回归（NO-GO 报告、证据与回归脚本，仍为 open；CI licence 未过）；创建 #1332/#1335/#1338/#1341 等 QA Issue | 已交付独立审计；未合并，失败项见未完成事项 |
| **Kimi 04（研究中心阅读体验）** | PR #1354 专业研究出版体验：编辑式研究中心、报告阅读增强、移动目录/图表/进度、无 JS 降级；30/30 静态、16/16 组件、52/52 浏览器；已由 ROLE 02 合并并部署 | 已合并上线（#1354），替换临时 tabs/旗舰卡；本轮已集成测试适配 |

> 说明：所有 PR 均使用仓库共享账号 ChazY11 提交；角色归属依据 PR 内容、文件边界与协作上下文判定。未交付的 Kimi 模块已记录缺口，未无限等待。

## 4. 关键 PR 清单（SHOWCASE-001）

| PR | 内容 | 合并结果 |
|---|---|---|
| #1326 | 工程：部署冻结 + 核心路由预热 | MERGED df729609 |
| #1327 | 产业深度：通稿 relevance gate（初版） | MERGED f80af240 |
| #1328 | ROLE 02：SHOWCASE-001 控制中心 CONTROL.md | MERGED e007cfb9 |
| #1330 | 工程：acceptance probe + 状态报告 | MERGED 9ce0242b |
| #1331 | 产业深度：内容状态/品牌数据/旗舰案例 | MERGED 3958780e |
| #1333 | ROLE 02：全局导航/视觉层/首页首屏/目录/发现页/研究中心旗舰 | MERGED 965cd59d |
| #1334 | 工程：冻结后验收状态 | MERGED 2e0bbdc4 |
| #1344 | ROLE 02：真实首页品牌定位与三路线 + TOC CSS 修复 | MERGED 6267f39b |
| #1345 | 工程：验收路由扩展 | MERGED 126d1506 |
| #1347 | ROLE 02：公共工程文档移除服务器地址 | MERGED e4daeac1 |
| #1350 | ROLE 02：相关性修复 + 首页/研究移动端打磨 + 多产品码链接 | MERGED f8c1a360 |
| #1352 | ROLE 02：README 品牌与定位统一 | MERGED 8a896b15 |
| #1353 | ROLE 02：品牌 404 + regulatory_approval 首条排序 | MERGED 5d744c68 |
| #1355 | ROLE 02：品牌 404 Content-Type 单一化 | MERGED b41ac85d |
| #1358 | 工程：器械之家采集修复 | MERGED be0df81b |
| #1360 | 工程/内容：部署验证与监管 ID 检查记录 | MERGED 682dbddc |
| #1361 | 工程/内容：首页 feed 排除 off-topic 通稿 | MERGED 4a49cfde |
| #1354 | Kimi 04：研究中心专业出版体验 | MERGED a0c30f2e |
| #1362 | ROLE 02：DI 链接、企业对比口径、README 文档链接、Pages CTA | MERGED b72765d7 |
| #1363 | 产业深度/工程：为 36 份研究报告回填稳定 source_id | MERGED b780622f |
| #1364–#1369 | 产业深度/工程：B10 方法标记、结构完整性测试、Infinity 消歧、DEAD FDA URL 修复、Silk 论文误配修复 | MERGED 0b702bb3 等 |

## 5. 三条旗舰演示路线验收结果

### 路线 A：品牌首页 → 研究中心 → GE HealthCare 超声技术演进 → FDA 原始证据

**状态：通过（200 / 证据链接存在）**

1. https://medradar.icu/ （200；首屏 ROUTE 01 入口「GE HealthCare 高端超声平台与 Voluson 技术演进」）
2. https://medradar.icu/library/D01 （200；标题「GE HealthCare 高端超声平台及 Voluson 技术演进」）
3. 报告页展示 K192159 / K250543 / K252328 / K261933 / K262393 等监管锚点，含 10 个 FDA PDF 原始链接（accessdata.fda.gov），以及站内 PDF 下载 /library/assets/pdf/D01.pdf（200）。
4. 站内证据页示例 https://medradar.icu/device?q=K262393 （200，Voluson/GE 相关）。

### 路线 B：搜索「美敦力 吻合器」→ 产品档案 → 技术参数/证据边界

**状态：通过（搜索保留企业+品类双上下文；技术参数缺口如实说明）**

1. https://medradar.icu/search?q=美敦力%20吻合器 → 303 到 https://medradar.icu/discover?q=美敦力%20吻合器 （200）。
2. /discover 同时给出「美敦力 / Medtronic」企业卡与「吻合器（FDA 产品码 GAG / GDW）」品类卡，分别链接企业档案与各产品码。
3. https://medradar.icu/company?q=Medtronic （200，美敦力企业档案：14 个注册名、98,258 台器械、1,682 个试验等真实聚合，口径写清）。
4. https://medradar.icu/code?code=GAG （200）与 /code?code=GDW （200）：GDW 页面列出 Covidien LP、Signia（20 台）、Tri-Staple 2.0、Endo GIA 等真实品牌/器械记录。
5. https://medradar.icu/device?query=Signia （200，Signia 品牌/器械记录）；https://medradar.icu/device?query=K160176 （200，Signia Stapler：批文 K160176、2016-04-26、1 条型号精确失效记录、3 份前代批文、公司级试验/论文/专利与 FDA 原始文件链接）。该页明确写「0 条规格 / 正文 3,939 字符、没有带单位的数值」——技术参数在公开摘要中缺失，页面不编造，展示的是可追溯证据与缺口。

### 路线 C：品牌首页 → 企业研究 → 迈瑞/飞利浦 → 产品与竞争分析

**状态：通过（200 / 两企业真实对比）**

1. https://medradar.icu/compare?q=Mindray,Philips （200；两列公司对比：注册设备、批文、失效记录、高风险批准、论文等真实指标，并明确法人口径差异）
2. https://medradar.icu/company?q=Mindray （200，Shenzhen Mindray Bio-Medical Electronics Co., Ltd.）
3. https://medradar.icu/company?q=Philips （200，Philips Medical Systems Nederland B.V.）
4. 研究中心相关患者监护旗舰：https://medradar.icu/library/A01 （GE CARESCAPE）、https://medradar.icu/library/A02 （Masimo SET）。

## 6. 桌面与移动端截图

以下截图由真实 Chrome（headless + CDP mobile emulation）在生产 https://medradar.icu 于最终发布版本拍摄；每张图为实际渲染视口，不是设计稿。

### 首页（1440px / 390px）

![首页 1440](screenshots/home-1440.png)
![首页 390](screenshots/home-390.png)

### 研究中心（1440px / 390px）

![研究中心 1440](screenshots/library-1440.png)
![研究中心 390](screenshots/library-390.png)

### 旗舰报告 D01（390px，手机阅读）

![D01 手机](screenshots/d01-390.png)

### 产品与企业（1440px）与混合查询发现页（390px）

![产品与企业 1440](screenshots/directory-1440.png)
![美敦力 吻合器 发现页 390](screenshots/discover-390.png)

### 企业对比（1440px）与公司档案（390px）

![公司对比 1440](screenshots/compare-1440.png)
![公司档案 390](screenshots/company-390.png)

### 每日情报（390px）

![每日情报 390](screenshots/daily-390.png)

**多宽度验收结果**：9 个关键页面（首页、研究中心、D01、产品与企业、发现页、公司档案、公司对比、每日情报、研究档案）× 10 个宽度（320/375/390/393/414/430/768/1024/1440/1920）= **90 次真实浏览器渲染，页面级横向溢出 0 次**。数据与截图证据位于 D:/DEPPSKK/showcase/final_audit/audit-final.json。

## 7. 未完成事项

1. **研究报告缺口**：研究中心在线 36 份（D10+B10+E10+A01–A06）；A07–A10 与 C01–C10 共 14 份尚未补研上线（原 HERMES 长期目标已按紧急指令暂停并保留恢复点）。
2. **Kimi 独立模块缺口**：Kimi 02 首页模块、Kimi 03 独立 UX 审计、Kimi 04 研究中心独立交付在窗口内没有 PR；ROLE 02 已接管首页、研究中心与 README，但仍缺一份独立第三方 UX 审计。
3. **真实设备测试**：移动端验收使用 Chromium/CDP 设备模拟（320–430px 等），未在实体 iPhone 17 Pro Max、Safari、微信内置浏览器上实测（见风险）。
4. **技术参数缺口**：如 Signia K160176 的 510(k) 摘要未公开带单位规格，产品页如实显示 0 条规格；这是数据源的公开限制，不是页面错误。
5. **历史遗留 PR/Issue**：PR #1293/#1281/#1279/#1288/#1269/#1258、#1201/#1290 等非展示关键路径仍开放；Issue #1060 等旧问题未纳入本次发布（本次混合查询路由已绕开其首页体验问题，但底层旧查询逻辑未全面替换）。
6. **批量链接检查**：关键入口逐项 200；自动批量探测在 80 个内部链接内 0 错误，继续高频探测触发公共限流 429（非死链），后续可在限流窗口内完成全量复测。

## 8. 已知风险

- **首页是实时情报**：首条与列表来自生产事件 API，会随采集与数据变化；已通过相关性门槛与排序保证当前 PADCEV/EVS 等 off-topic 通稿不占首条，但无法承诺会面当天某条具体内容不变。
- **外部链接**：FDA accessdata 原始 PDF 链接由浏览器直接访问；部分网络/地区可能返回 403 或需要浏览器验证，站内设备页与 PDF 仍可用。演示时建议先打开站内页面，再点击原始文件。
- **公共限流**：生产公共入口存在每分钟请求限制；演示时避免多人同时并发刷新/批量爬取，重要页面可提前预热。
- **服务资源**：生产主机磁盘使用率曾约 91–92%，负载波动；工程侧已冻结并发部署与保留回滚点，但未在本次做容量扩容。
- **兼容性**：Chromium 桌面与 Android 风格模拟通过；Safari/iOS 与微信浏览器的字体、滚动、下载行为未实机验证。
- **README 下游内容**：顶部品牌已统一；README 后半部分历史技术章节可能仍含旧时间点数字，建议会面前只引用顶部产品入口与当前报告，不引用旧统计。

## 9. 回滚方式

1. **回滚基线**：7bb3706cb34c0bc74bd1de0ebca10ff12acabbdf（36 份研究内容在线、基础首页/导航已验证）。
2. **触发条件**：首页/搜索/研究中心任一 P0 不可用；页面出现严重横向溢出；5xx；关键数据/证据回归；发布后核心路线不可达。
3. **执行**：由 ROLE 02 通过现有部署工具的回滚路径（deploy_release.sh / tools/deploy.py --rollback，按部署历史选择基线）恢复生产；发布冻结只在统一发布时放行。
4. **回滚后复验**： /、/daily、/library、/library/D01、/directory、/discover、/company?q=Medtronic、/compare?q=Mindray,Philips 逐项 200；确认 36 份报告与 PDF 可用；记录回滚时间、原因与验证结果。
5. **对象**：所有生产发布与回滚由 ROLE 02 统一执行；其他 Agent 不直接操作生产。

## 10. Founder 可直接打开的真实链接

- 品牌首页：https://medradar.icu/
- 每日情报：https://medradar.icu/daily
- 研究中心（36 份）：https://medradar.icu/library
- 旗舰报告 D01（GE 超声）：https://medradar.icu/library/D01
- 旗舰报告 A01（GE CARESCAPE）：https://medradar.icu/library/A01
- 旗舰报告 A02（Masimo SET）：https://medradar.icu/library/A02
- 产品与企业：https://medradar.icu/directory
- 美敦力 × 吻合器 检索路由：https://medradar.icu/discover?q=美敦力%20吻合器
- 美敦力企业档案：https://medradar.icu/company?q=Medtronic
- 吻合器 FDA 产品码 GDW：https://medradar.icu/code?code=GDW
- Signia Stapler 证据页：https://medradar.icu/device?query=K160176
- 迈瑞 / 飞利浦对比：https://medradar.icu/compare?q=Mindray,Philips
- 控制中心：https://github.com/ChazY11/medradar/blob/main/docs/showcase-001/CONTROL.md
- 协调 Issue：https://github.com/ChazY11/medradar/issues/1329

## 11. 验收记录摘要

- 最终生产代码版本 CI（PR #1355）：15 项检查全绿；合并 commit b41ac85d。
- 本地/CI 定向测试：showcase/导航/front/event_focus/library/alpha_gate 相关测试全部通过（如 29、42、44、75 等批次）。
- 事件相关性：生产 API 中 PADCEV focus=off_topic（generic_newswire_without_device_signal）；首页首条已从 PADCEV/8-K 切换为 regulatory_approval 真实医疗器械注册公告。
- 404：浏览器请求返回 HTTP 404 + 单一 Content-Type: text/html; charset=utf-8，页面含「这个页面没有找到」、搜索框与四个返回入口。
- 移动端：90 组页面×视口审计 0 页面级横向溢出；D01 320px、compare 768px 单独复测通过。
- 本报告为 ROLE 02 自审结合真实浏览器与 HTTP 自动化验证；Kimi 03 独立 UX 审计未交付，已在未完成事项中列明。


## 12. 夜间追加整合（12:45 CST 最终更新）

### 新增交付
- **Kimi 04 正式交付并入主分支**：PR #1354（研究中心专业出版体验）已合并并部署。研究中心现为编辑式研究出版物：旗舰专题、研究统计、组合筛选、近期发布、A/B/D/E 分卷目录、报告阅读增强（进度、当前章节、复制链接、返回位置、图片弹窗、移动目录默认收起、PDF 固定入口），样式与脚本限定在 mr-library，无外部依赖。原临时 tabs/旗舰卡被替换，相关测试已同步更新。详见 docs/showcase-001/RESEARCH-UX.md。
- **Kimi 03 独立审计已到达**：PR #1357（NO-GO 报告、36 份 PDF 检查、真实浏览器回归脚本与证据）与 Issue #1332/#1335/#1336/#1338/#1339/#1341 等；PR 仍未合并（CI licence 未过），其结论作为独立 QA 证据保留，不与 ROLE 02 自审混淆。

### 本轮已修复并部署的独立 QA 项
- **#1342 DI 链接**：_identifier_chips 直接拼接已生成的安全链接，不再二次转义；生产 /device 页面 DI 显示为可点击 AccessGUDID 链接（已验证 escaped=False，链接存在）。
- **#1351 企业对比口径**：集团分支补齐 group_entities，每个单法人列设置 level=entity；Mindray/Philips 不再出现“集团 vs 单法人”误判；Medtronic vs Johnson & Johnson 的每法人器械/试验/专利数值已恢复非空计算（已在线验证）。
- **#1346 README 404 链接**：README.md / README.zh-CN.md / README.tr.md 的 Platform/Explore/Documentation 链接改为 GitHub Pages 静态文档绝对地址。
- **#1340 GitHub Pages 入口**：docs/index.html 首屏加入「Open live product → https://medradar.icu/」，并注明该页是 2026-10-31 静态研究快照；GitHub Pages 已在线测到 CTA。
- **#1343 首页通稿与 Infinity 消歧**：主分支已合并 #1361（feed 排除 off-topic）、#1365（Infinity 多候选消歧 + 多词查询）、#1369（Silk 品牌不再匹配丝素材料论文）。生产 /search?q=Infinity 现落到「Infinity · 多个器械候选」页，候选页未出现 Silk Fibroin / DNA-Silk 论文。
- **#1348/#1364/#1366/#1368**：B10 missing_method 标记清理、36 份报告结构完整性测试、14 个失效 FDA 来源 URL 替换为已验证 openFDA 记录与来源 URL 可达性审计均已合并。
- **#1349**：8 份 PDF 近空白尾页的审查记录已产出（PR #1354），修复归出版流水线后续处理。

### 当前生产版本与验收
- 生产运行版本更新为 **0b702bb3aa432a08a2a8207207a501dfbea32bb1**（已部署并校验成功）。
- 生产核验：研究中心 mr-library 新 UI 生效；首页/研究中心/目录/发现页/D01 PDF/对比/404 可用；D01 的 10 个 FDA 原始 PDF 链接仍存在；GitHub Pages CTA 已出现。
- 研究中心新 UI 浏览器审计：390/1440 已通过；320/768/1024/1920 追加审计进行中（已看到 320/768/1024 无页面级横向溢出）。

### 仍未解决（独立 QA NO-GO 保留项，须如实告知 Founder）
- **P0 数据身份/证据归属**：P200029 的 TheraSphere 论文错配、K213799 直接前代含 K043103、技术参数/证据正文损坏（#571/#573/#574/#575）；LigaSure 仍只落泛 GEI 产品码（#1060）；Infinity 已消歧但未逐一复核 73 篇历史关联论文。
- **运维自检**：最新自检记录仍有失败项（audit evidence、number census、first-party links、entry probe、night verdict、event sweeps 等）且公共入口动态地址仍不适合长期引用（#1339/#1336）；本次部署的 deploy drift 需由工程侧按同一 SHA 重新记录完整 selfcheck。
- **其他**：#1357 独立 QA PR 未合并（licence/CI）；实体 iPhone/Safari/微信未实测；A07–A10/C01–C10 14 份研究报告尚未补研。
- 因此：三条指定旗舰路线可用于演示，但当前版本的独立 QA 结论仍为 **NO-GO（自由现场演示/开放访客）**，不得对外宣称全部问题已解决。
