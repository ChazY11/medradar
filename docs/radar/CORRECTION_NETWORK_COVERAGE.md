# 修正：F 产业活动不是缺口（我上一轮审计写错了）

`AUDIT_INTEL_210.md` 里我写「F 产业活动：缺口，完全没查过」。**这句话是错的**，这一轮查清了。

## 事实（`tc` 实测）

```
usaspending_procurement：302 条事件 · 最新 2026-12-07T13:14Z（2 天前）
按月分布：2026-12  11 条 · 11 月 35 · 10 月 81 · 9 月 56 · 8 月 37
注册表判定：F 产业活动 — **覆盖** — usaspending_procurement(OPERATIONAL)
网络汇总：今天能产出情报的网络 **4/6**；缺口：D 科研与临床、E 知识产权
```

F 一直在产出，`--max-pages 1` + 30 天窗口只是**吞吐偏小**（每月 11–81 条），不是断。

## 我为什么写错

两个原因，都值得记：

1. **我拿了一张过期的快照当结论**。审计里那张「3/6、缺口 D/E/F」是从 `DEGRADED 12` 那份输出直接抄的，而那份输出**产生于 openFDA 窗口修复之前**。修完之后 F 就变回 OPERATIONAL，我没有重跑。
2. **「缺口」这个词太容易写成断言**。它其实是一个**带时间戳的判定**——同一条道今天算缺口、三天后可能算覆盖。写进审计时必须写「截至何时、由哪个工具判定」，否则下一个人（包括我自己）会把它当成永久事实。

## 修正后的六个网络（截至 2026-12-09 21:xx，由 `source_registry.py` 判定）

| 网络 | 判定 | 依据 |
|---|---|---|
| A 商业与战略 | 覆盖 | sec_edgar · hkex_news · cninfo_announcements（均 OPERATIONAL） |
| B 媒体与长尾 | 覆盖 | news_medtechdive 等多个 OPERATIONAL；draeger BLOCKED、philips CONNECTED |
| C 监管 | 覆盖 | openFDA 四子源（device CONNECTED；recall/pma/maude DEGRADED 但仍在产出）+ MHRA + Health Canada |
| **D 科研与临床** | **有源但无事件** | nih_reporter 已修队列（+92）但器械相关新公告为零（已证）；crossref/europepmc/pubmed CONNECTED |
| **E 知识产权** | **有源但无事件** | uspto_patents DEGRADED（本地表冻结 2026-09-09，上游 503 + DNS 不通） |
| F 产业活动 | **覆盖** | usaspending_procurement OPERATIONAL，302 条，最新 2026-12-07 |

**4/6 覆盖**，不是我上一轮写的 3/6。

## 下一步（不变，只是把 F 从缺口里划掉）

1. D：不是「修」而是「等 + 扩范围」——NIH 器械相关产出本就是每月几条；可考虑补 `crossref`/`pubmed` 的事件抽取（它们现在只 CONNECTED，没有事件）；
2. E：等资源（出网/DNS · PatentsView key · 匿名替代源）——第八次提出；
3. **纪律**：以后写「缺口」必须带「截至 <时间>、由 `source_registry.py` 判定」，并且**每个十轮审计前重跑一次判定**，不抄旧输出。
