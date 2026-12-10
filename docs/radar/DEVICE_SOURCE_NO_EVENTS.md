# 为什么 `openfda_device` 有 6,945 条观测、0 条事件（257 轮）

## 一、先更正上一轮我写错的一个数

256 轮我说「`openfda_recall` 的 `intel_event` 为 0」。实测：

```
openfda_recall   obs 6,795  · 全部 PUBLISHED · 事件 **106** · 最新 2026-12-02
```

那个「0」来自积压探针的「已发布」列——**它统计的是队列状态，不是事件**。同一个坑（用错列）在 253/254 轮已经犯过一次，这是第二次。

## 二、真正的 0：`openfda_device`

```
openfda_device   obs 6,945 · 全部 PUBLISHED · 事件 **0** · 最新 None
抽样：BodyGuardian Remote Monitoring System | 2026-11-25 | published_at None | regulatory_record
event_at 为空的条数：0 / 6,945      ← 日期是有的
```

记录有标题、有日期、有 `record_type`，唯独没有事件。

## 三、原因是一行：抽取器没有这个 endpoint

`medradar/intelligence/events/regulatory.py:30`：

```python
SOURCES = (
    ("510k",   "decision_date",     "regulatory_approval", 0.90, 0.55),
    ("pma",    "decision_date",     "regulatory_approval", 0.90, 0.65),
    ("recall", "event_date_posted", "safety_event",        0.90, 0.70),
    ("event",  "date_received",     "safety_event",        0.85, 0.60),
)
```

四条对应 510(k) / PMA / 召回 / MAUDE。**`device`（UDI 设备注册表）不在里面**——所以它的观测永远不会变成事件。

这不是 bug，是**没有做**：注册表是一张目录，不是事件流。

## 四、要不要做？先把两种可能说清

| 做法 | 产出 | 风险 |
|---|---|---|
| 把每条注册记录当事件 | 一次能刷出 6,945 条「新器械」 | 绝大多数是老器械被重新登记，**噪声淹没信号** |
| 只把**首次出现**当事件（`first_observed_at` 落在窗口内） | 每天真正新登记的器械 | 需要按 `official_identifier` 去重，且要容忍重复行 |

第二种才符合目标函数（「发现重大变化」而不是「发现目录有多大」）。但它依赖一个前提：**我们的注册表快照本身是增量的**——
如果每次全量重抓，`first_observed_at` 就全是抓取时间，等于把整张表判成「今天新增」。

## 五、前提已验证：这是增量抓取，所以「首次出现即事件」可行

```
openfda_device 总数 6,945 · 近 1 天首见 **0** · 近 7 天首见 **2**
```

**2 / 6,945**——说明快照是增量的，`first_observed_at` 记录的是「我们第一次见到它」，
不是「今天全量重抓」。因此这个源可以做成事件源，而且产量很低：

```
约 2 条/周 · 每条都是真正新登记的器械
```

信噪比比「把 6,945 条都当事件」高三个数量级。**下一轮就做这个**：
在 `regulatory.py` 的 `SOURCES` 之外新增一条 `device` 车道（按 `first_observed_at` 窗口取新登记），
事件类型用封闭词表里表示「产品进入名录」的那一个（若词表里没有，先加词表项而不是硬塞进 `regulatory_approval`）。

## 六、当前各监管源的真实状态（一次看全）

```
源               观测      事件   最新事件      说明
openfda_510k        0     310   2026-11-29    观测表为空、事件照出（old bulk 路径）
openfda_pma       999     221   2026-11-27
openfda_recall  6,795     106   2026-12-02
openfda_maude  33,643      83   2026-10-11    近期车道已把 2026 年数据拉进来
openfda_device  6,945       0    —            抽取器未覆盖（本文）
```

`openfda_510k` 的「0 观测 / 310 事件」也值得查——它说明事件与观测两条链在某些源上是**脱钩**的，
这类脱钩会让「覆盖率」类的判断失真。
