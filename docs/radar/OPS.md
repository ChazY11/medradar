# OPS — 这台机器上跑着什么，怎么动它

写给接手的人。这里的每一条都是**实测过的当前状态**，不是设计意图；有疑问时以服务器为准，并回来改这份文件。

审计十九（round 190）写下它，因为在那之前：仓库里的 `LAUNCH_001_RUNBOOK.md` 描述的是 `releases/<sha>` + `app`
符号链接的原始布局，而实际部署用的是 `releases/intel-v4-202611231850` 覆盖解包；`DEPLOYED_SHA` 停在 11 月 21 日
的 `ecb10da`，而 37 个提交之后已在跑。**知识在提交信息里和我的记忆里，不在仓库里。**

## 一、布局

```
/srv/medradar/radar/releases/intel-v4-202611231850/   正在跑的代码（app → 这里）
/srv/medradar/radar/app -> releases/intel-v4-...      符号链接，web 单元从它取 web/dist
/srv/medradar/radar/DEPLOYED_SHA                      部署的提交（由 deploy_radar.sh 或 deploy_stamp.py 写）
/srv/medradar/radar-venv/                             web/scheduler 用的 virtualenv
/srv/medradar/reference_slim.db                       设备注册表与全部关联表（2.7 GB）
/srv/medradar/intel/corpus510k/                       510(k) 批文正文
/srv/medradar/intel/papers/                           论文全文与边车
/srv/medradar/data/radar/                             快照、缓存、隧道地址、quiet 日志
```

## 二、单元与它们的故障后果

**清单见文末的生成段**（`tools/ops_doc.py` 从部署清单、夜间脚本与 `data_inventory` 读出）。这里只写清单读不出来的东西：哪一个挂了，用户会看到什么。

- **站点挂了**，`/` 直接 502。这是唯一一个立刻所有人都知道的故障。
- **两个隧道各自独立**：localhost.run 掉了只丢中国境内的入口，Cloudflare 掉了只丢海外的入口；本机 127.0.0.1:8791
  仍然可访问。地址会周期性轮换，旧地址回 502 不代表站点挂了。
- **调度器挂了**，页面照常读得到，但"实时"块停更——这是最容易不被发现的一个，因为看起来一切正常。
- **夜间任务挂了**，所有物化表停在旧值：`/sources` 的「数据库存」会显示哪份数据 48 小时没动过。
- **intel pipeline 挂了**，语料与失效索引停更，同样是慢性的、只在 `/sources` 上看得见。

## 三、部署（两条路，只有一条会写戳记）

> 为什么是这个布局、为什么两条隧道、为什么缺口分三种说法——写在 [DECISIONS.md](DECISIONS.md)，每条都附了它怎么被实测出来。

**正规路径** `deploy/scripts/deploy_radar.sh`：建 release 树、切 `app`、daemon-reload、等 `/healthz`、
**写 `DEPLOYED_SHA`**。

**实际常用路径**（多数轮次）：把 `medradar/` 解包覆盖进 `releases/intel-v4-.../`，`systemctl restart
medradar-radar-web`，然后**手工补一次戳记**：

```
python3 <release>/tools/deploy_stamp.py --root /srv/medradar/radar --sha <commit>
```

跳过这步不会报错——所以夜间任务里有一条 `deploy stamp` 步骤，戳记比 release 目录旧一周以上就标 warn。

**重启后立刻预热一次**（第 76 轮）：

```
sudo -u medradar /srv/medradar/radar-venv/bin/python <release>/tools/warm_pages.py
```

实测（2 vCPU）：重启后的冷页面 `/ops 3.98s · /sources 3.13s · /device 2.12s`，五个页面一共 **12 秒**；预热之后
第一个读者看到的是缓存命中。**部署时没人在等，这 12 秒就该在这里付掉**。

同一个工具带 `--check --budget 2.5` 时是自检的第 15 项：任何页面超过 2.5 秒就说明预热没跑或机器被占满。

> 一个曾经误导过我们三次的数字：用 `curl -u` 量到的 0.7–1.2 秒**不是读者的延迟**。门禁用 PBKDF2（24 万次）校验
> 口令，浏览器只在第一次付这笔钱、之后靠会话 cookie；`curl -u` 每次都重算，于是把哈希成本记在了页面上。带 cookie
> 实测同一页面是 **2 毫秒**。

## 四、数据从哪来

| 数据 | 生产它的东西 | 落在哪 |
| --- | --- | --- |
| 设备/批文关联/MAUDE/专利/试验 | `intel-pipeline`（持续） | `reference_slim.db` |
| 论文全文与索引 | `preprint_nightly.sh` 的 papers 步骤 | `intel/papers/` + `paper_meta` |
| 科技地图快照 | 夜间 `map` 步骤 | `data/radar/map_page.json` |
| 失效索引 | 夜间 `failure sweep` | `maude_failure_index` |
| 每领域上升词 | 夜间 `rising terms` → `tools/rising_terms.py` | `field_rising` 表 |
| 无正文缓存 | 页面与导出共用 | `data/radar/bodyless.json` |

## 五、自检

```
python3 <release>/tools/selfcheck.py            # 全部检查，一条命令
python3 <release>/tools/selfcheck.py --quick    # 跳过两个慢的探针
```

它跑的是下面这些，逐项给出 ok / FAIL / skip，失败那行旁边写着它意味着什么：

| 检查 | 失败意味着 |
| --- | --- |
| `deploy_drift.py` | 服务器上的文件与仓库不一致，重建会丢掉这些改动 |
| `deploy_stamp.py` | `DEPLOYED_SHA` 比 release 旧一周以上 |
| `ops_doc.py --check` | 这份文档的生成段与来源不一致 |
| `host_audit.py` | 有对外监听不在白名单里 |
| `store_probe.py` | 表被弄坏时某页静默返回空，或读路径偷偷建表 |
| `quiet_report.py` | 被吞掉的异常记录管道坏了 |

工作机上没有 live 路径，那几项报 **skip 并写明原因**——不报成失败，否则报告会被学会忽略。

**有两项需要本机输入，缺了就是 skip：**

- `export audit` 需要口令。门禁只存 `MEDRADAR_ALPHA_HASH`，**从服务环境里恢复不出明文**，所以它读
  `/etc/medradar/export-audit.cred`（mode 600、属主 `medradar`、内容一行 `user:password`）。这份文件**不在仓库里**，
  由部署创建；缺了它会明确报 skip，而不是假装通过。
- `deploy stamp` 与 `deploy drift` 需要那台机器上的 live 文件；工作机上自然没有。

## 六、门禁与公开面

站点在 HTTP Basic 口令之后（用户 `alpha`）。口令通过 web 单元的环境变量设置，**不在仓库里**；换口令要同时改
`/etc/systemd/system/medradar-radar-web.service.d/` 下的配置并重启。

两条公网入口的可达性不同，`/sources` 的「公网入口」一节写着哪条从哪个网络实测过——**不要把两条当成同一条**。

## 七、已知会骗人的地方

- `DEPLOYED_SHA` 只在走 `deploy_radar.sh` 时自动更新（见第三节）。
- `/sources` 上物化计数最多旧一天；任何与实时计数矛盾之处，以实时为准（审计十八）。
- 隧道地址会周期性轮换；旧的会回 502，那不是站点挂了。

<!-- GENERATED:START -->

### 单元与命令（由 tools/ops_doc.py 从部署清单生成）

| 单元 | 作用 | 仓库副本 |
| --- | --- | --- |
| `medradar-warm.service` | — | `deploy/ops/medradar-warm.service` |
| `medradar-warm.timer` | — | `deploy/ops/medradar-warm.timer` |
| `medradar-watchdog.service` | — | `deploy/ops/medradar-watchdog.service` |
| `medradar-entry-probe.service` | — | `deploy/ops/medradar-entry-probe.service` |
| `medradar-patent-window.service` | — | `deploy/ops/medradar-patent-window.service` |
| `medradar-pma-project.service` | — | `deploy/ops/medradar-pma-project.service` |
| `medradar-pma-project.timer` | — | `deploy/ops/medradar-pma-project.timer` |
| `medradar-reference-backup.service` | — | `deploy/ops/medradar-reference-backup.service` |
| `medradar-radar-web.service` | — | `deploy/systemd/medradar-radar-web.service` |
| `medradar-radar-scheduler.service` | — | `deploy/systemd/medradar-radar-scheduler.service` |
| `medradar-public-tunnel.service` | — | `deploy/systemd/medradar-public-tunnel.service` |
| `medradar-preprint.service` | 每天 04:20 跑的夜间任务本体 | `deploy/systemd/medradar-preprint.service` |
| `medradar-preprint.timer` | 夜间任务的定时器 | `deploy/systemd/medradar-preprint.timer` |
| `medradar-radar-tunnel.service` | — | `deploy/systemd/medradar-radar-tunnel.service` |
| `medradar-intel-pipeline.service` | — | `deploy/systemd/medradar-intel-pipeline.service` |

### 服务器上的脚本（同一份清单）

| 路径 | 仓库副本 |
| --- | --- |
| `/srv/medradar/ops/radar_health.py` | `deploy/ops/radar_health.py` |
| `/srv/medradar/radar/app/deploy/ops/Caddyfile.radar` | `deploy/ops/Caddyfile.radar` |
| `/etc/polkit-1/rules.d/50-medradar-warm.rules` | `deploy/ops/50-medradar-warm.rules` |
| `/etc/systemd/system/medradar-radar-web.service.d/cwd.conf` | `deploy/systemd/medradar-radar-web.service.d/cwd.conf` |
| `/etc/systemd/system/medradar-radar-web.service.d/intel.conf` | `deploy/systemd/medradar-radar-web.service.d/intel.conf` |
| `/etc/systemd/system/medradar-radar-web.service.d/quiet.conf` | `deploy/systemd/medradar-radar-web.service.d/quiet.conf` |
| `/srv/medradar/intel/preprint_nightly.sh` | `deploy/preprint_nightly.sh` |
| `/srv/medradar/intel/public_tunnel.sh` | `deploy/scripts/public_tunnel.sh` |
| `/srv/medradar/intel/cloudflared_tunnel.sh` | `deploy/scripts/cloudflared_tunnel.sh` |
| `/srv/medradar/intel/pipeline.py` | `deploy/intel/pipeline.py` |
| `/srv/medradar/intel/fill_papers.sh` | `deploy/intel/fill_papers.sh` |
| `/srv/medradar/intel/fill_patents.sh` | `deploy/intel/fill_patents.sh` |
| `/srv/medradar/intel/harvest_papers.sh` | `deploy/intel/harvest_papers.sh` |
| `/srv/medradar/radar/releases/intel-v4-202611231850/tools/host_audit.py` | `tools/host_audit.py` |

### 夜间任务的步骤（从脚本里的 mark 调用读出）

1. `code leaders`
2. `specialty stats`
3. `store probe`
4. `query audit`
5. `radar run`
6. `paper index`
7. `field links`
8. `field trends`
9. `rising terms`
10. `done`

### 每份数据的用途（从 data_inventory 读出）

| 数据 | 回答什么 |
| --- | --- |
| 设备注册表与全部关联表 | UDI 设备、批文关联、MAUDE 索引、专利、试验 |
| 510(k) 批文语料 | 已归档的批文正文，逐份可查 |
| 论文全文语料 | 已归档全文与每篇的边车文件 |
| 科技地图快照 | 公司与主题的关系，页面直接读它 |
| 无正文记录缓存 | 知道存在但拿不到正文的那批，一天重扫一次 |
| 公网地址记录 | 当前地址与变更历史 |
| 510(k) 血缘 | 每份批文声称的前代器械，夜间重建 |
| 论文摘要缓存 | 降级为摘要的那批，夜间每次补 40 条 |

### 自检工具

- `tools/deploy_drift.py` —— 服务器上的文件与仓库不一致——重建会丢掉这些改动
- `tools/deploy_stamp.py` —— DEPLOYED_SHA 比 release 旧一周以上——部署没更新戳记
- `tools/backup_reference.py` —— 参考库没有可用备份、最新备份已过期，或它缺了当前库里的表——这个库能重建，但要 50 分钟且依赖 FDA 源文件在场
- `tools/disk_headroom.py` —— 磁盘余量低于夜间重建所需（约 3 GB）——站点仍然 200，但部署与夜间任务已经在 ENOSPC 上失败
- `tools/ops_doc.py` —— OPS.md 的生成段与来源不一致
- `tools/host_audit.py` —— 有对外监听不在白名单里
- `tools/store_probe.py` —— 表被弄坏时某个页面静默返回空，或者读路径偷偷建表
- `tools/quiet_report.py` —— 被吞掉的异常记录管道坏了
- `tools/tool_smoke.py` —— 有工具在假环境里就跑不起来——它上线后的第一次执行就是故障现场
- `tools/closure_scan.py` —— 模块级函数引用了只在工厂里存在的名字，运行时是 NameError
- `tools/export_audit.py` —— 有导出的身份列整列为空（字段改名而导出没跟上）
- `tools/remeasure.py` —— 一次性手测的数字变了——Cardinal Health 的器械数/批文数与记录不符
- `tools/budget_audit.py` —— 页面上某个预算常量与夜间脚本实际传的值不一致——读者据以规划的那个数已经过期
- `tools/caddy_config_check.py` —— 域名上线那天的反代配置写错了——端口一开才发现，那时站点是down的
- `tools/nightly_syntax.py` —— 夜间脚本解析不了——定时器会死在第 N 行，而账本可能一行都不写
- `tools/budget_rows.py` —— 某一夜跑了专利步骤却没有记请求数——「每晚 N 家」这类速率无法被验证
- `tools/audit_evidence.py` —— 最新审计引用的数与库/文件不一致——审计的证据表本身就过期了
- `tools/number_census_check.py` —— 页面上出现了新的、说不出从哪来的数字——要么给它来源，要么明确接受
- `tools/number_provenance.py` —— 一个页面上的数追不到来源，或重算结果与页面不符
- `tools/first_party_audit.py` —— 页面上的标识符点不到原始记录（NCT / PMA / 510(k) / 专利号）——看见号却到不了那条记录
- `tools/checklist_audit.py` —— 评审表与代码不符，或有检查没被评审——缺评审就是缺口，不是通过
- `tools/corrections_doc.py` —— 更正清单过期——说错的话改过了，但仓库里那份清单没跟上
- `tools/claims_doc.py` —— 手写断言清单过期，或有断言写着「由某检查覆盖」而那个检查不存在
- `tools/preprints_audit.py` —— 页面上那四个数（总数/降级/源方无/未查）与文件里重算出来的不一致——读者看到的是一个不能复现的数
- `tools/entry_plan_audit.py` —— 反代配置与升级命令说的不是同一件事——照注释做会装到不存在的路径，或指向错的端口
- `tools/entry_promote.py` —— 入口状态判不出来——探测本身失败（DNS 或不许出网）
- `tools/basis_check.py` —— 页面上写的数与库里的数用了不同的口径——同一件事在页上和在库里不是一个数
- `tools/stats_parity.py` —— 页面读到的数量与库里的实际数量不一致——页面在报告旧快照
- `tools/source_parity.py` —— 页面没有提到一个已经停止的数据源——沉默与健康在读的人眼里是一样的
- `tools/source_freshness.py` —— 有数据源今天新坏掉了——之前是好的，现在不再更新
- `tools/selfcheck_sensitivity.py` —— 有检查项连一个能证明它会红的测试都没有——它绿着，不代表它在看（部署上没有测试目录，这一项在开发机上量）
- `tools/night_consistency.py` —— 页面上的「多久以前」与最近跑完的夜晚不一致——读者拿到的是一个不描述这台部署的年龄
- `tools/export_parity.py` —— 导出物不自报行数，或与页面上的数不一致——下载出去的东西没法核对
- `tools/patent_audit.py` —— 页面上的专利数字与库不一致——两个数并排的地方最容易漂移
- `tools/entry_probe_check.py` —— 站外实测过期或缺失——「80/443 不通」这句话已经不是关于现在的说法了
- `tools/truncation_audit.py` —— 有计数描述的是切片、却写着是全量——这是已经犯过三次的那类错误
- `tools/link_audit.py` —— 有链接的参数名路由不接受——点了也不会被过滤
- `tools/warm_pages.py` —— 部署后页面还没热——第一个读者会替我们付冷启动的钱
- `tools/answer_audit.py` —— 四路数字与代码/数据库对不上——同一个词在页面上和库里各算了一次
- `tools/night_verdict.py` —— 最近一次夜间任务没跑完，或有步骤不是 ok——页面上的红字现在会在这里先响
- `tools/wal_health.py` —— 「参考库的读写不会被一个卡住的读事务拖住」——WAL 涨大或服务外有人在持有它，那时每页都慢而没人知道为什么
- `tools/marked_cells_check.py` —— 标记为「测量值」的格子变多了——census 看不见它们，所以每一格都要有人确认它仍是测量
- `tools/stall_audit.py` —— 有管道连续 3 晚报告成功但数量没变——可能是源没有新内容，也可能是源停了
- `tools/db_open_check.py` —— 服务打不开参考库——首页能用不代表 /trials 能用，两者取连接的方式不同
- `tools/gap_audit.py` —— 有缺口码未登记，或「我们还没做」没说清是谁的事
- `tools/selfcheck.py`
- `tools/live_breakage.py`
- `tools/patent_sources.py`
- `tools/access_paths.py`
- `tools/rising_terms.py`
- `tools/fill_abstracts.py`

<!-- GENERATED:END -->
