# 事件完整性：8 条事件的标题与实体互相矛盾

**轮次**：EVOLUTION-002 R27（2026-12-11 09:5x CST）
**工具**：`tools/ops/event_integrity.py`（只读）
**实测**：1,956 条事件 → **8 条（0.4%）**标题没说到它自己的主体

## 一、怎么发现的

R26 查「跨源边」时，两条「同一个 NIH 项目被写了两次」的事件让我去看原始行。看到的却是：

```
ev_715bdaa8e7289d911c86ffd5  sec_edgar  investment
  标题  UNIVERSITY OF PITTSBURGH AT PITTSBURGH 获 National Institute on Drug Abuse 资助 …
  主体  AxoGen
ev_f618b9e78afe4125f1f40a0a  sec_edgar  corporate_change
  标题  Tactile Systems · 8-K item 2.02,7.01,9.01
  主体  Medtronic plc
```

标题说的是 A，实体说的是 B。这不是「跨源关联」，这是**同一行内部自相矛盾**。

## 二、原因

`Event.event_id` 由 **（event_type, event_date, 参与方）** 导出（`schema.py`：*"the same deal found twice is
the same id"*）。而库里存在**就地改写实体**的工具——`backfill_counterparty.py` 的
`UPDATE intel_event SET entities_json=?, extra_json=?, title=? WHERE event_id=?`、
`recompute_event_ids.py` 的 id 重算。于是：

1. 一行先按原始记录写入（标题来自源记录，实体来自源记录）；
2. 某个回填工具按 **company_key / counterparty** 命中它，改写了 `entities_json`；
3. 标题没跟着改 → id 仍由新参与方导出，标题仍说旧主体。

**指纹**：5 条 SEC 样本的 `updated_at` 全都晚于 `first_detected_at`（12-06 首见，12-06/12-08 改写）。

## 三、判据（刻意保守）

去掉 `corp/inc/ltd/plc/gmbh…` 等噪声词后，**主体的词在标题里命中 ≥60%** 才算「标题说到了它」。

- 太严 → `BOSTON SCIENTIFIC CORP` vs `Boston Scientific` 会被误判（1,856 条好行里的大多数都带后缀）；
- 太松 → `UNIVERSITY OF PITTSBURGH … 资助` + 主体 `AxoGen` 会漏判。

60% 是拿这四类真实行调出来的，写进 `COVERAGE` 常量，并有测试钉住上下界。

## 四、这 8 条（不能用于任何统计）

```
sec_edgar (5)
  ev_f618b9e78afe4125f1f40a0a  主体 Medtronic plc        标题 Tactile Systems · 8-K item 2.02,7.01,9.01
  ev_493a5ba5e19fe9c429febe74  主体 Becton Dickinson     标题 ARIZONA STATE UNIVERSITY… 获 NIMH 资助
  ev_715bdaa8e7289d911c86ffd5  主体 AxoGen               标题 UNIVERSITY OF PITTSBURGH… 获 NIDA 资助
  ev_d83f6107eb1c3f4e1bfd7b6d  主体 DarioHealth          标题 UNIVERSITY OF PITTSBURGH… 获 NIDDK 资助
  ev_57ebb954dc74882479576079  主体 Sensus Healthcare    标题 MEDICAL COLLEGE OF WISCONSIN… 获 NHLBI 资助
news_prnews_health (3)
  ev_17665f6484630ee022631edc  主体 SomnoMed…            标题 J&J launches Monarch robotic surgery…
  ev_47efc6f149fa25d11000e1b3  主体 Halozyme…            标题 Summit Care Management Celebrated…
  （第 3 条同类：RSS 条目与实体配对错位）
```

## 五、下一步

1. **R28 根因修复**：`recompute_event_ids.py` / `backfill_counterparty.py` 改写实体时必须同时重算 id 或
   同步标题；两者都不做的，禁止 `UPDATE entities_json`。
2. **R29 可见性**：把这 8 条从 `/api/radar/events` 的默认结果里标出（`title_subject_mismatch: true`），
   首屏显示「这条的标题与实体不一致」，而不是静默展示。
3. 把这条件审计接进每次事件的写入流程（写入后自检，不一致就拒绝 + 记录），让这类行从源头不再产生。
