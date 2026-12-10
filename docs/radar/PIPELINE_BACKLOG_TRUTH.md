# 发现延迟的真正分母是队列：**66,182 条观测卡在 AI_PENDING**（253 轮实测）

251 轮把 MAUDE 的 2026 年数据抓进来了（2,055 条），产品页却不会因此变新。本轮量清了为什么。

## 一、抓到了 ≠ 进事件表

```
intel_event(openfda_maude)   83 条 · 最新 2026-10-11
observation(openfda_maude)   33,643 条 · 最新 2026-10-29
```

差在 `processing_state`：

```
maude        AI_PENDING 26,921 · PUBLISHED 6,722
全局         AI_PENDING 66,182 · PUBLISHED 16,209
```

**产品读事件表，事件表读 `PUBLISHED`，而 66,182 条观测还排在 AI 队列里。**

## 二、按源看积压（前六）

```
源                     待处理      已发布
openfda_maude          26,921      6,722
crossref               14,091      1,166
openfda_device          6,945          0
openfda_recall          6,795          0
nih_reporter            5,296        106
openalex                3,122      6,709
```

`openfda_device` 与 `openfda_recall` 的**已发布是 0**——它们的抓取并非没有成果，`PUBLISHED` 的只有抓取这一环；这两条监管源一份事件都还没进事件表。

## 三、`advance` 的吞吐量测不出准确值，但有上界

```
python -m medradar.radar.cli advance --limit 500
→ 跑了 10 分 24 秒仍未结束（客户端在 600 秒处超时，服务端仍在跑）
```

`--limit 500` 跑 10 分钟以上 ⇒ **吞吐 < 48 条/分钟**，且单轮上限只有 400（默认）。

按这个上界算 66,182 条的排队时间：

```
66,182 / 48 ≈ 1,379 分钟 ≈ 23 小时（最好情况）
66,182 / 400（默认 limit）→ 需要 165 轮
```

**而每次抓取还在往队尾加人**（本轮观察期间 `AI_PENDING` 从 65,682 涨到 66,182）。

## 四、结论：这是一个结构性欠账，不是「慢慢会好」

```
抓取 → observation（快，60 秒 6,722 条）
     → AI 富化队列（慢，< 48 条/分钟）
     → intel_event → 页面
```

第二阶段的目标函数是「披露→发现的延迟」。现在的瓶颈已经**不在抓取**（MAUDE 60 秒能拉 6,722 条），
而在**中间这段富化队列**。继续加源只会让队列更长。

## 五、本轮交付

```
tools/probes/probe-backlog-eta.py    按源列出 AI_PENDING / PUBLISHED；给 --rate 才算 ETA
```

刻意设计：**没有 `--rate` 就不给天数**——猜出来的 ETA 比没有更糟（本仓库已有多条同型教训）。

## 六、下一轮（三条候选，按性价比）

1. **给 `advance` 加吞吐实测**：跑固定 60 秒，数 `PUBLISHED` 增量，得到一个真实速率；
2. **判断富化是否必要**：若事件抽取可以只依赖结构化字段（器械号、日期、报告类型），
   `openfda_device` / `openfda_recall` 这类高价值监管源可以走「不富化直接发布」的快车道；
3. **给队列加可见性**：`/sources` 上目前看不到积压，运营者不知道自己在排 23 小时的队。
