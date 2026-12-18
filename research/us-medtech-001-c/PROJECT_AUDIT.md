# 项目、环境与研究系统接管记录

时间：2026-12-17。分支基线：main `a19ab3567dca376c8d0d5b42b377760709a24362`。

## 项目定位

MedRadar 面向医疗器械研发、产品与竞争情报人员，核心价值是让数字回到 FDA 等原始记录，并让缺口说明原因。它不是销量/市场份额/风险率估算器，不是实时预测产品。此次研究将沿用这一边界，把“公开证据能回答什么”与“研发内部设计仍未知什么”并列呈现。

## 架构与数据

- 生产站是服务端渲染、无 JavaScript 也可阅读的只读站点，主要入口包括 `/search`、`/device`、`/research`、`/lineage`、`/intel`、`/paper`、`/trials`、`/sources`。
- 设备档案由 UDI、510(k)/PMA、FDA 文档段落、MAUDE、试验、专利和论文等证据组成；规格从已归档 FDA 正文抽取。生产大型 `reference_slim.db` 与雷达账本不进入 Git，因此本地 clone 不含生产数据库。
- 研究记录与器械页共享部分 FDA sidecar 证据；基础批准和补充批准需要隔离，predicate 不能直接等同技术前代。
- 本分支仅从当前 main 新增 `research/us-medtech-001-c/`，不修改应用代码、部署文件或冻结实验。

## 三机角色与本轮权限边界

仓库 `docs/radar/HOST_ROLES.md` 记录：新大机用于抓取、抽取、OCR 与大语料跑批；tc 用于 Web、反代隧道和轻量调度；tc2 用于公网可用性哨兵与监管增量。本轮可用通道是 GitHub MCP、公开 HTTP、 shell 和研究/文档 Skills，没有三台主机的交互式 SSH 管理工具或凭据，因此没有执行服务器端命令、refresh、部署、清理或备份操作。生产结论全部来自 `https://medradar.icu` 的真实只读请求。

## 已执行的现场动作

1. 阅读项目 AGENTS、产品愿景、状态、架构、OPS、主机角色、部署差异和历史记忆。
2. 建立独立分支与本地 worktree，确认大型 SQLite 不在仓库。
3. 建立 verifier v1 和失败基线，所有后续检查自动留痕。
4. 对生产站执行 33 条只读探测，HTTP 200 33/33，保存 URL、查询、耗时、页面标题、原始 HTML SHA-256、标识符与证据链接。
5. 直接查询 openFDA，建立 HARMONIC、Sonicision、ECHELON、Signia、da Vinci、Mako 的身份与批文候选集；开始下载官方 PDF 并抽取文本。

## 工具与能力盘点

- GitHub：官方 MCP 可读写授权仓库；本任务只写独立研究分支。
- 研究：公开 Web、openFDA、AccessGUDID、FDA 原件、企业资料、论文与专利。
- 文档：Markdown-first，HTML + Paged.js 生成 PDF，最终全页渲染与 contact sheet 检查。
- 可复用资产：`scripts/probe_medradar.py`、`scripts/collect_fda.py`、`verifier/v1/verify.py`，后续增加证据卡、制图与构建脚本。
- 插件选择：本任务为器械技术研究，不把金融插件当作技术证据来源；公司财报仅在商业模式部分作为补充。
