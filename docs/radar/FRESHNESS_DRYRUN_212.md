# 固定 72h 换「每源实测节拍」：只读试算（ENG-212）

上一轮留下一个问题：注册表判 DEGRADED 用的是 `max(cadence_hours × 3, 72h)`，而开放的源（周更、月更）会被固定 72h 误判。这一轮**先试算再改规则**——不改判定，只用历史数据算出「每个源真实的发布节拍」，看换过去会发生什么。

## 方法

对每个源取库内**不同事件日期的中位间隔**（= 它实际多久出一条），实测窗口 = `max(3 × 中位间隔, 7 天)`；与新事件距今天数比。

## 试算结果（`tc`，2026-12-09）

| 源 | 日期天 | 中位间隔 | 距今天 | 现窗口 | 实测窗口 | 现判定 → 新判定 |
|---|---|---|---|---|---|---|
| health_canada | 3 | 85 天 | 6 天 | 72h | 255 天 | DEGRADED → **OPERATIONAL** ← 误报 |
| news_devicetalks | 3 | 7 天 | 19 天 | 72h | 21 天 | DEGRADED → **OPERATIONAL** ← 误报 |
| openfda_recall | 29 | 1 天 | 7 天 | 72h | 7 天 | DEGRADED → **OPERATIONAL** ← 误报 |
| sec_edgar | 115 | 2 天 | 6 天 | 72h | 7 天 | DEGRADED → **OPERATIONAL** ← 误报 |
| nih_reporter | 86 | 2 天 | 72 天 | 72h | 7 天 | DEGRADED → DEGRADED（真） |
| openfda_maude | 10 | 1 天 | 60 天 | 72h | 7 天 | DEGRADED → DEGRADED（真） |
| openfda_510k | 53 | 1 天 | 10 天 | 72h | 7 天 | DEGRADED → DEGRADED（真） |
| openfda_pma | 47 | 1 天 | 12 天 | 72h | 7 天 | DEGRADED → DEGRADED（真） |
| uspto_patents | 251 | 7 天 | 91 天 | 72h | 21 天 | DEGRADED → DEGRADED（真） |
| cninfo / hkex / mhra / medtechdive / prnews / procurement | 3–111 | 1–5 天 | 0–2 天 | 72h | 7–15 天 | OPERATIONAL → OPERATIONAL |
| news_mdo / medcity / mpo / odt | 1–2 | 样本不足 | 6–89 天 | — | — | 无法判定（要更多历史） |

**净效果：4 个误报消除，5 个真问题保留。** 这正是我想要的形状——降级表变短，但**留下的每一条都是真的**。

## 四条「样本不足」值得单独说

`news_mdo`(1 天日期)、`news_medcity`(1)、`news_mpo`(1)、`news_odt`(1) 各只有 1–2 个不同日期，**没法算节拍**。它们不该被当成「健康」或「坏」，应该单列一个状态——比如 `UNMEASURED`，并且**任务变成「先让它积累到 3 个日期」**，而不是继续判它 DEGRADED。这是下一轮的一个具体动作。

## 这轮为什么只试算、不改判定

改判定会让「降级表」这张全公司唯一能看懂的覆盖图变化。上一次我拍 72h 就一次把 18 个 OPERATIONAL 砍到 7 个——方向对，但**窗口是拍的不是量的**。这次先算出换过去的结果、确认误报与真问题能分开，下一轮带测试落地。

## 下一轮

1. 在 `source_registry.py` 实现「实测节拍窗口」+ 测试（构造一个「周更、6 天前有数据」的假源，断言 OPERATIONAL；一个「日更、60 天没数据」的假源，断言 DEGRADED）；
2. 加 `UNMEASURED` 状态（日期样本 < 3），把它与 DEGRADED 分开；
3. 落地后重跑一次六网络判定，与本文表格逐行对照——**数字对不上就是实现错了**。
