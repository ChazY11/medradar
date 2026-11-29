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

## 二、单元（7 个在跑 + 3 个定时）

| 单元 | 作用 | 挂掉会怎样 |
| --- | --- | --- |
| `medradar-radar-web` | 127.0.0.1:8791 | 站点 502 |
| `medradar-radar-scheduler` | 站点内部调度 | 页面仍可读，实时块停更 |
| `medradar-public-tunnel` | localhost.run 出站 ssh → 中国境内可达地址 | 公网入口消失（本地仍可访问） |
| `medradar-radar-tunnel` | Cloudflare quick tunnel → 海外可达地址 | 只丢海外入口 |
| `medradar-intel-pipeline` | 抓取 → OCR → MAUDE 扫描 | 语料与失效索引停更 |
| `medradar-preprint.timer` | 每天 04:20 夜间任务 | 所有物化表停在旧值 |
| `medradar-radar-backup.timer` | 每日台账备份 | 只影响可回溯性 |

## 三、部署（两条路，只有一条会写戳记）

**正规路径** `deploy/scripts/deploy_radar.sh`：建 release 树、切 `app`、daemon-reload、等 `/healthz`、
**写 `DEPLOYED_SHA`**。

**实际常用路径**（多数轮次）：把 `medradar/` 解包覆盖进 `releases/intel-v4-.../`，`systemctl restart
medradar-radar-web`，然后**手工补一次戳记**：

```
python3 <release>/tools/deploy_stamp.py --root /srv/medradar/radar --sha <commit>
```

跳过这步不会报错——所以夜间任务里有一条 `deploy stamp` 步骤，戳记比 release 目录旧一周以上就标 warn。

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
python3 <release>/tools/deploy_drift.py --root <release>     # 17 个 live 文件 vs 仓库
python3 <release>/tools/deploy_stamp.py --check              # 戳记与 release 年龄
python3 <release>/tools/store_probe.py                       # 表被弄坏时页面是否还诚实
python3 <release>/tools/quiet_report.py --top 10             # 被吞掉的异常
```

## 六、门禁与公开面

站点在 HTTP Basic 口令之后（用户 `alpha`）。口令通过 web 单元的环境变量设置，**不在仓库里**；换口令要同时改
`/etc/systemd/system/medradar-radar-web.service.d/` 下的配置并重启。

两条公网入口的可达性不同，`/sources` 的「公网入口」一节写着哪条从哪个网络实测过——**不要把两条当成同一条**。

## 七、已知会骗人的地方

- `DEPLOYED_SHA` 只在走 `deploy_radar.sh` 时自动更新（见第三节）。
- `/sources` 上物化计数最多旧一天；任何与实时计数矛盾之处，以实时为准（审计十八）。
- 隧道地址会周期性轮换；旧的会回 502，那不是站点挂了。
