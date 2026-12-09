# 一个「OPERATIONAL 由旧快照满足」的源（ENG-202 实测）

阶段二第一条发现，来自对上一阶段审计里「三个源 80–90 天零新增」的追问。结论不是「这些源本来就慢」，而是**注册表把陈旧重发判成了正常运转**。

## 事实链（`tc`，2026-12-09 实测）

1. `tools/ops/scan_patents.py` 读的是**本地参考库** `/srv/medradar/reference_slim.db`（不是 API）：

   ```
   reference = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", …)
   ```

2. 该库的 `bulk_patent` 表：**991 行**，日期范围 `2005-08-25 → 2026-09-09`。
   **最新一条是 91 天前。** 车道跑出来的 20 条事件，最新授权日正是 `2026-09-09`。

3. 上游增量是断的，两条路都不通：

   | 通道 | 实测 |
   |---|---|
   | `google_patents` | `patent_fetch_attempt` 表里今天多次尝试，全部 **HTTP 503**（`TransientHttpError: 503 Service Unavailable`） |
   | `search.patentsview.org` | 盒子上 **DNS 解析失败**（`Name or service not known`），请求直接不可达 |

4. 注册表却把它记为正常：

   ```
   source_state: ('uspto_patents', 'ENABLED', 'bulk patent table; incremental upstream currently 503', 24.0, 1)
   注册表汇总: 数据源 28 个 · … · OPERATIONAL 18
   ```

`access_reason` 里已经写着 **"incremental upstream currently 503"**——也就是说「上游断了」这件事**有人知道**，但 `access_state` 仍是 `ENABLED`，注册表仍把它算进 18 个 OPERATIONAL。

## 为什么这是系统性问题，不是一次性疏忽

`tools/ops/source_registry.py` 对 OPERATIONAL 的判定规则是：

> **OPERATIONAL**：最近一次成功 + 观测数 > 0 + **本次运行有事件产出**

「本次运行有事件产出」这一条**无法区分两件完全不同的事**：

* 从上游取到了**新**东西（真的在运转）；
* 从本地冻结表里取到了**旧**东西（看起来在运转）。

`uspto_patents` 属于后者：它每轮都能"产出事件"（20 条），所以每轮都通过判定。**这正是指令里点名禁止的「回填当实时」——只不过回填的不是运行记录，而是一张 91 天没更新的本地表。**

而 `source_yield.py`（阶段一为回答"哪个源不值得跑"而写）是唯一发现它的工具：它按**事件日期**算，所以报出「近 7 天零新增」。

## 下一轮的修法（不改判定规则就会重演）

改判定，而不是改数据：OPERATIONAL 需要**至少一条事件落在来源自身的预期新鲜窗内**（专利按周/按日、监管按天、媒体按小时——`cadence_hours` 已经在表里，可以推）。缺这一条时：

* 降到 **DEGRADED**，`access_reason` 写明「本地快照 `最新=<日期>`，距今天 N 天」；
* 于是面板上「知识产权网络」不再显示为健康，**缺口会被看见**。

同时补一条护栏测试：**用一张日期全是旧的假表跑注册表，必须判 DEGRADED 而不是 OPERATIONAL**。这条测试写出来以后，同类「旧快照冒充实时」在任何源上都过不了。

## 顺带记录的两条边界

1. `patentsview` 需要 API key（且当前 DNS 不通）——这是**需要资源**的项，按指令「缺资源一次性列清」：要恢复专利增量，需要（a）出网/DNS 可达，或（b）一个可用的 PatentsView key，或（c）换一个可匿名访问的专利源（如 EPO OPS 需要 key；USPTO bulk 需要定期下载大文件）。
2. 本轮**没有**改动任何判定规则：先把事实钉住，下一轮带测试一起改。
