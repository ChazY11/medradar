# 更正：`PUBLISHED` 掉到 400 不是数据丢失；真问题是 **`AI_DONE` 为 0**（254 轮）

253 轮我把它写成「P0 生产事故：`PUBLISHED` 被刷回 `AI_PENDING`」。**那个判断是错的**，
本轮定位到写入者，并核准了数据。错要写清，因为这类错误会让下一个人去修一个没坏的东西。

## 一、写入者在哪里（代码证据）

`medradar/radar/engine.py:272-286`：

```python
# 先发布：把排队中的观测标成 PUBLISHED（**事件就在这一步写出**）
for row in ledger.raw("SELECT observation_id FROM observation WHERE processing_state IN ('RAW','CLASSIFIED','LINKED') LIMIT ?"):
    ledger.set_processing_state(row["observation_id"], PROC_PUBLISHED)

# 再富化：把已发布的观测重新标成 AI_PENDING 并投递 ai_enrichment 任务
if enqueue_ai:
    for row in ledger.raw("SELECT observation_id, latest_version_id FROM observation WHERE processing_state='PUBLISHED' AND observation_status='ACTIVE' LIMIT ?"):
        ledger.enqueue_task(row["observation_id"], kind="ai_enrichment")
        ledger.set_processing_state(row["observation_id"], PROC_AI_PENDING)
```

**这是设计行为，不是事故**：发布在前（事件已出），富化在后（状态回到 `AI_PENDING`）。

## 二、核准后的数字

```
observation 状态全量     AI_PENDING 81,991 · PUBLISHED 400 · **AI_DONE 0 条**
intel_event（真事件）    1,935        ← 与 253 轮之前完全一致，没有丢
maude 事件               83 · 最新 2026-10-11   ← 未受影响
```

**事件一条没少。** 我上一轮用「`PUBLISHED` 的数量」当「已发布成果」，
而它其实是个**瞬时状态**——同一行发布完立刻被改成 `AI_PENDING` 去排队。

## 三、真正的问题：`AI_DONE` = 0

```
AI_PENDING  81,991
AI_DONE     0
```

富化**从来没有完成过**。这不是「队列长」，是**队列只增不减**：

- 每轮 `engine.py` 都会把 `PUBLISHED` 的行搬进 `AI_PENDING`；
- 而 `ai/worker.py` 只有三条出路：`AI_FAILED`、`AI_FAILED`、`AI_DONE`——现在一条都没出现。

也就是说富化阶段是一个**黑洞**：不产出、不报错、不留痕，只吸走状态。

## 四、这一轮我犯的错（记下来）

| 我上一轮说的 | 实际 |
|---|---|
| 「`PUBLISHED` 从 16,209 掉到 400，这是 P0 事故」 | 瞬时状态的正常流转，事件一条没少 |
| 「下一轮先定位写入者」 | 写入者是 `engine.py` 的**设计行为**，写进了文档注释 |
| 「可能是并行会话/我自己把状态刷回去」 | 都不是；每轮都会这样 |

**形状**：`PUBLISHED` 这个名字听起来像「成果」，实际是「刚发完、还没进富化队列」的过路状态。
命名骗了我，而我照着名字用了它——与 `LEARNINGS.md` 里「一个数在对错的题目上」同型，这是我第 N 次犯。

## 五、本轮交付

`tools/probes/probe-backlog-eta.py` 校准：

```
observation 状态全量: AI_PENDING 81,991 · PUBLISHED 400
intel_event（真事件，页面读它）: 1,935
⚠ AI_DONE 为 0：富化**从来没有完成过**，队列只增不减——这是结构性死路，不是积压
```

三条口径固定下来：

1. **成果看 `intel_event`**，不看 `observation.processing_state`；
2. `PUBLISHED` 标注为「瞬时态」，不许再当指标；
3. `AI_DONE == 0` 单独报警——它比任何积压数字都严重。

## 六、下一轮（真问题）

1. **查 `ai/worker.py` 为什么一条 `AI_DONE` 都没有**：是没被调度、被限流、还是每条都失败但失败也没落库；
2. 若是没被调度：`enqueue_task` 的队列在哪（没有任务表 → 可能只在内存里，重启即丢）；
3. 富化若确实跑不起来，就要**明确降级**：把 `enqueue_ai` 关掉，让观测停在 `PUBLISHED`，
   页面已经能用（事件已发布），而不是让 8 万条状态在队列里空转。
