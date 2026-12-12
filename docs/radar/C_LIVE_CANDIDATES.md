# C 监管：能产生 live 的通道候选（实测，2026-12-12）

## 2026-12-12 复核 · 从器械专页和周报正文取数

前三批对授权的判断只适用于当时试过的入口。无需会话、付费接口或浏览器挑战也有可读的器械专用源。
部署主机对下列入口均返回 200。按 12 月 12 日 03:18 UTC 取回的公开内容在临时库回放，21 天窗口：

| 源 | 列表与计数单位 | 首次回放 | 原样重跑 |
| --- | --- | ---: | ---: |
| bfarm_fsn | 德英 RSS，按 BfArM 通告编号 | 40 个版本，24 份通告 | 新增 0 |
| mhra_fsn | GOV.UK Content API，周报正文的 MHRA reference | 3 期，30 份通告 | 新增 0 |
| fda_device_alerts | FDA 器械专页，按页面标识 | 2 条早期警示，9 条召回确认通告 | 新增 0 |

这是可复现的**回放**，不是上线后抢先发现的数量。德国按首次可见语言版本的 pubDate、英国按周报首次公开时间、
美国按表格日期（只有日精度）记录。现场安全通告、早期警示和已确认召回不可混用。厂商通知日、事故日不能从这三种时间推出。
同一行动在不同地区出现时仍是多份监管文件，不应加总成多起事故。BfArM 是滚动的各 20 条，周报每次最多读 6 期，
FDA 仅是该机构选登条目。只取引用、标识、公开元数据和链接，不转载附件。

定时路径为 `medradar-events.timer` → `deploy/intel/scan_events.sh` → `python -m medradar.intelligence.events.scan_notices <source>`。
不传 `--store` 即为只读演练。结构异常记失败，不把错误页面当空窗。停用可回退对应 step，历史版本保留。

## 为什么需要这份表

`tools/ops/network_liveness.py` 量出来：C 网络的 live 只有 2 条，而 backfill 有 819 条。
原因不是我们没在扫，是**批量接口自身滞后**：

| 源 | 自身滞后（中位） | 结论 |
|---|---:|---|
| `openfda_510k` | 831 h | 批量接口永远晚两周 ⇒ live 结构上不可能 |
| `openfda_pma` | 975 h | 同上 |
| `openfda_recall` | 879 h | 同上 |
| `openfda_maude` | 1,455 h | 同上 |

上游实测：`https://api.fda.gov/device/510k.json?sort=decision_date:desc` 最新 **2026-11-29**，
当天是 2026-12-12，差 13 天。所以要让 C 网络有 live，**必须换「当天就说话」的通道**。

## 候选通道与实测结论

| 候选 | 实测（HTTP / 条目 / 器械信号） | 结论 |
|---|---|---|
| `fda_press` `https://www.fda.gov/.../press-releases/rss.xml` | 200 · 20 条 · **器械 0 条** | **不可用**：该 feed 是药品/生物制品批准为主（前 10 条全是药） |
| `fda_recalls` `https://www.fda.gov/.../recalls/rss.xml` | 200 · 20 条 · **器械 0 条** | **不可用**：食品与兽药召回为主（麦片、饼干粉、宠物药） |
| `https://www.fda.gov/.../medical-devices/rss.xml` | **404** | 不存在，不要接 |
| `https://www.fda.gov/medical-devices/.../recently-approved-devices` | 200 · 34.5 KB · `device`×44 | **候选**：HTML 页，需按发布日期解析；内容并非每日更新 |
| `https://www.fda.gov/medical-devices/medical-device-safety/medical-device-recalls` | 200 · 178.8 KB · `device`×39 | **候选**：同上，HTML 列表 |
| `https://www.gov.uk/drug-device-alerts.atom` | 200 · **50 条** · 最新 2026-12-09 | **候选**：与已有的 `mhra_alerts` 很可能同源同内容，需去重后才有价值 |

## 已可用的 live 通道（已有 live 样本）

| 源 | live | 说明 |
|---|---:|---|
| `mhra_alerts` | 2 | GOV.UK 搜索接口，条目一发布就能取到 |
| `hkex_news`（A 网络） | 4 | 港交所公告，属 A 而非 C |

## 结论与下一步

1. **FDA 的两条 RSS 不接**——不是取不到，是取到的不是器械。这类"200 就接入"正是本项目禁止的做法；
   代码留在 `medradar/intelligence/events/fda_rss.py`，并用测试钉住它的过滤行为（药品批准、食品召回都必须被丢掉）。
2. C 网络的 live 只能从**器械专属页面**来。下一步优先级：
   - `recently-approved-devices`（HTML，按发布日期列出清关/批准）——需要写一个按日期解析的适配器；
   - `medical-device-recalls`（HTML）——同上；
   - `gov.uk/drug-device-alerts.atom`——先与 `mhra_alerts` 做同源去重，重复就不要接。
3. 判据不变：`network_liveness` 上 C 网络出现 ≥1 条 live，且 `discovery_latency` 的 C·live 行不为 0。

生成依据：本文的每个数字都来自 2026-12-12 在部署主机上的实测（curl + `tools/ops/network_liveness.py`）。

## 第二批候选（第 307 轮实测，2026-12-12）

| 候选 | 实测 | 结论 |
|---|---|---|
| `https://www.gov.uk/drug-device-alerts.atom` | 200 · 50 条 · 最新 2026-12-09 | **不接：与 `mhra_alerts` 同一份内容** |
| `https://www.fda.gov/medical-devices/.../recently-approved-devices` | 200 · 34.5 KB · **无日期、无 K/P 号** | 导航壳，正文不在 HTML 里（需 JS） |
| `https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?...` | 200 · 44 KB · **只返回检索表单** | 需 POST/会话，不接 |
| `https://www.tga.gov.au/news-events/alerts` | **000（连不上）** | 不接 |
| `https://www.tga.gov.au/rss/alerts` | **403** | 不接 |
| `https://www.health.gov.au/news` | **403** | 不接 |

### Atom 与 `mhra_alerts` 是同一份内容的证据

```
Atom 前 4 条标题                         库里 mhra_alerts 最近 4 条
DSI/2026/017 加热腹带…                   2026-12-09  同上
Safe use of insulin pumps…               2026-12-08  同上
Steriflush prefilled syringes…           2026-12-03  同上
MHRA Safety Roundup: November 2026       2026-11-26  同上
```

标题与日期逐条对应 ⇒ 接它就是给同一条情报建第二个账本，违反「跨源去重」。
`tests/test_c_live_sources_are_not_duplicates.py` 把这个判断钉住。

## 结论（第 307 轮更新）

C 网络目前**唯一能产 live 的仍是 `mhra_alerts`（2 条）**。
FDA 侧的三条路（综合 RSS / 器械专属页面 / accessdata 检索库）分别是：无器械内容、导航壳、检索表单。
要继续推进 C·live，剩下两条更重的路：

1. 给 `accessdata` 的检索表单写 POST 采集（要处理会话与分页）；
2. 找 EUDAMED / 各国主管当局的**日更器械清单**（多数有 WAF，需逐一实测）。

## 第三批候选（第 308 轮实测，2026-12-12）

| 候选 | 实测 | 结论 |
|---|---|---|
| `accessdata.fda.gov/.../pmn.cfm`（POST 检索） | 200 · 2,187B · 正文只有 `Challenge Validation` | **机器人校验**，自动化采集被拒 |
| `cmde.org.cn/xwdt/shpgzgg/`（器审中心） | **HTTP 202** · 2,450B | 反爬挑战，不接 |
| `gov.br/anvisa/.../noticias-anvisa` | 200 · 445,821B · 含 `antibot` 表单 | 反爬，不接 |
| `canada.ca/.../medical-devices.html` | 200 · 59,426B | 落地区（无逐条日期），要另找其数据库 |
| `ema.europa.eu/en/news` | 200 · 96,337B | 欧盟药品为主，器械不在其管辖 |

**结论**：C 网络能自动采集且带日期的通道，目前只有 `mhra_alerts` 一条。
其余全部落在三类里：机器人校验、反爬表单、落地区。

这意味着 **C·live 的增长速度等于 MHRA 发布器械告警的速度**（实测约每周 1–2 条），
不是我们扫描慢。要让 C·live 有量级变化，只有两条路：

1. **授权数据源**（付费或注册制：如 EUDAMED 完整导出、各国主管当局数据接口）；
2. **换采集形态**（浏览器渲染 + 人工验证码，成本与不稳性都高，不建议作为常态）。

这一条要写清楚给创始人：**C 网络是六条里唯一受"通道授权"卡住的一条**，不是工程量问题。
