# `pages_router` 里到底有几层缓存（ENG-208 实测）

原计划：把「两层缓存」抽成对象后接线。**实测推翻了这个前提**——里面有**五层**，语义各不相同，盲目接线会改行为。

## 实测（`tc`，2026-12-09，行 11231–13450）

```
cache 相关引用合计 91 处

cache                页面级 TTL          dict[str, tuple[float, str]]
_timeline_cache       LRU（按访问淘汰）    popitem(last=False)，是 OrderedDict
_ledger_stats_cache   指纹 + 值            get("fingerprint") / get("value")
_units_cache          指纹 + 值            get("fingerprint") / get("value")
_recent_cache         指纹 + 1 小时新鲜窗   fingerprint + at + value，5 处
```

## 为什么不能一次接完

| 缓存 | 失效条件 | 换成 `PageCache` 会怎样 |
|---|---|---|
| `_timeline_cache` | **容量**（LRU） | TTL 语义不同：满而不淘汰 → 内存长；或该留的被扔 |
| `_ledger_stats_cache` / `_units_cache` | **数据指纹** | 用 `FingerprintCache` 是对的 |
| `_recent_cache` | 指纹 **且** 1 小时内 | 直接换会**丢掉新鲜窗**——行为变化，不是重构 |

也就是说：**`FingerprintCache` 能覆盖 2 个（`_ledger_stats_cache`、`_units_cache`），第 3 个（`_recent_cache`）需要「指纹 + TTL 双条件」，`_timeline_cache` 需要「容量上限」，`cache` 才是纯 TTL。**

第 207 轮建的 `PageCache` / `FingerprintCache` 只覆盖了两种语义里的两种。**要接完，还得补 `LruCache`（容量）与 `FingerprintTtlCache`（指纹 + 新鲜窗）。**

## 本轮的决定

**不动 `pages_router`。** 理由：
1. 计划基于「两层」的错误前提，实测是五层、四种语义；
2. 每一层接错都是**行为变化**，而行为变化的放行条件是页面快照 0 页不同——但快照只能发现渲染差异，**发现不了「该重算时没重算」**（缓存只影响新鲜度，不影响内容）；
3. 这个文件反复出事的形状就是「按错误的理解动手」。

## 下一轮（= 收尾审计轮）建议

把这条写进审计的「仍未闭合」清单：**`pages_router` 的拆分在第 1 步（对象化）完成、接线未动，原因是实测发现五层缓存四种语义**。真正的接法需要先补两个缓存类型，再逐层接、每层单独一次压测（用「改动数据后是否重算」验证，而不只是快照）。

这比「接完再说」慢，但它是唯一能证明**没有把缓存接错**的路径。
