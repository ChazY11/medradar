# 第 6 轮（S-134）：停顿时抓到的现场

> 这是**工程调查**，不是每 10 轮的数据源审计；审计格式要求的专利证据行不在这里，也不该在这里。

## 先纠正我上一轮的错误结论

上一轮我写「这台箱子超卖了」并把第 6 轮的目标定成迁走/限流。**60 秒差分把这个说法否了**：

```
web 进程            8.5%   （配额 150%）
artex ×2            3.1%
barad_agent         1.0%
kworkers            1.3%
全机合计            0.28 核 / 2 核   （14%）
web cgroup 限流     0 次 / 60s
```

**没有超卖。** 我上一轮的依据是瞬时 `ps`（95%）与 load1（~2），那是采样假象，不是 60 秒的平均。这一条必须留在案上：`ps` 的 `%CPU` 是进程生命期均值，load1 在有 IO 等待时也会高，两者都不能用来断言"CPU 被抢"。

## 那停顿是什么

用 `tools/probe_healthz.py`（本轮新增）在停顿发生的**那一秒**抓现场，而不是事后猜：

```
CATCH code=0 elapsed=8.05s error=TimeoutError
  thread states: 3 S python · 1 R python
  cpu.stat: nr_throttled 149 / nr_periods 5948（2.5%）· throttled 3.4s
  listen/estab: 1 listen · 2 established
  py-spy MainThread: EpollSelector.select（**空闲**）
  py-spy worker:     TKGQuery.snapshot_cached → json.loads(json/__init__.py:299)
  py-spy worker:     _cached_view (api.py:117)   ← 第二个请求在等同一把锁
```

事件循环**空闲**、cgroup **没被限流**、端口在 listen、连接已建立——而 `/healthz` 8 秒不答。唯一能同时解释这一切的是 **GIL**：
`json.loads` 的 C 实现在整个解析期间**持有 GIL**，事件循环线程拿不到解释器锁，于是 healthz 排队。

定向验证：停顿后第一次请求 **13.6 秒**才返回 200，紧接着的 5 次是 **35–61 毫秒**。慢的是"重建快照"那一次，不是请求本身。

## 结论（写进 KNOWN_ISSUES 的 K-50）

`technology_map` 在缓存过期时重建 TKG 快照（`SNAPSHOT_CACHE_TTL_SECONDS = 600`），重建里的 `json.loads` 持有 GIL 约 13 秒。
这 13 秒里整个服务无法应答，包括不碰数据库的 `/healthz`；watchdog 连续计到 6 次失败 → 重启 → stop 超时 → SIGKILL → 读者看到 20–60 秒的 `000`。

**这不是"箱子太小"，也不是"某个页面慢"，是"一个请求能把解释器锁住"。**

## 下一轮（第 7 轮）的方向

按性价比排序，三条都能去掉 GIL 冻结：

1. **把重建移出进程**（子进程解析，父进程只接收已序列化的结果）——彻底，但要改数据流；
2. **缩小快照**：调用方要的是摘要还是全图？若页面只需要摘要，重建一个小的；
3. **冷缓存时不阻塞**：立刻返回 503「正在重建」并在后台建，请求永不等待 13 秒。

第 3 条最小、最快见效，但要注意：后台建仍然持 GIL，只是没有请求在等它——所以它能救 healthz，救不了那 13 秒里的所有人。真正治本的是第 1 条。
