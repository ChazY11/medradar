"""`pages_router` 里的两层缓存，抽成可以单独测的对象。

背景（第 204 轮实测）
--------------------
`pages_router` 一个函数 **2,216 行**（占 `pages.py` 的 16%），同时承担四件事：路由注册（122 条）、
两层缓存、数据装配、降级兜底。四件的失效方式完全不同（404 / 旧数据 / 数字错 / 500），却共享一个
函数作用域——**任何一处都能悄悄影响其它三处**。

这一轮只做第 1 步：把两层缓存搬出来，做成独立对象并单独测。**先建、先测，下一轮才接进 router。**
（第 195 轮我在同一个函数里直接改，连中两个运行期错误——那次教训的成本是四轮。）

两层缓存分别解决什么
--------------------
* `PageCache`：**页面级 TTL**。落地页要数 520 万设备行、卷 40,731 个语料文件（5.8 s）；一个设备档案
  要攒 clearance/failure/trial/patent/paper 清单（12.6 s）。几分钟内这两个数不会变，而读者等十二秒
  就认为工具坏了。
* `FingerprintCache`：**按数据身份失效**。第 107 轮踩过：直接关掉页面缓存让 `basis_check` 变诚实，
  代价是 `/radar` 单页约 6 s，因为它要开 3.5 GB 的参考库。数据在两次夜间任务之间不会变，
  所以**新鲜渲染仍可复用一个键控在数据库身份上的值**：`realpath + st_mtime_ns + st_size`。
  数据一变 → 指纹变 → 重算。这与「图省事的缓存」是两回事：**失效条件是数据的身份，不是时间。**

两者都不做 IO、不读配置、不 import 仓库内部模块——这样它们能被单测直接钉住行为。
"""

from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any, Callable


class PageCache:
    """按 key + TTL 缓存渲染好的页面字符串。一个 key 一条，过期即弃。"""

    def __init__(self, ttl_seconds: float = 300.0, *, clock: Callable[[], float] = time.monotonic) -> None:
        self.ttl = float(ttl_seconds)
        self._clock = clock
        self._entries: dict[str, tuple[float, str]] = {}
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> str | None:
        entry = self._entries.get(key)
        if entry is None:
            self.misses += 1
            return None
        at, value = entry
        if self._clock() - at > self.ttl:
            self._entries.pop(key, None)
            self.misses += 1
            return None
        self.hits += 1
        return value

    def put(self, key: str, value: str) -> None:
        self._entries[key] = (self._clock(), value)

    def invalidate(self) -> None:
        self._entries.clear()

    def stats(self) -> dict[str, int]:
        return {"hits": self.hits, "misses": self.misses, "size": len(self._entries)}


class FingerprintCache:
    """按**数据身份**（不是时间）失效的单值缓存。

    `fingerprint()` 返回当前数据身份的字符串；与缓存时不同就重算。
    指纹函数本身要便宜（`stat` 级别），否则缓存省下的时间又花在算指纹上。
    """

    def __init__(self, fingerprint: Callable[[], str], *, compute: Callable[[], Any] | None = None) -> None:
        self._fingerprint = fingerprint
        self._compute = compute
        self._key: str | None = None
        self._value: Any = None
        self.recomputes = 0

    def get(self, compute: Callable[[], Any] | None = None) -> Any:
        key = self._fingerprint()
        if self._key is not None and key == self._key:
            return self._value
        builder = compute or self._compute
        if builder is None:
            raise ValueError("FingerprintCache 需要 compute 回调（构造时或 get 时提供）")
        self._value = builder()
        self._key = key
        self.recomputes += 1
        return self._value

    def stats(self) -> dict[str, Any]:
        return {"recomputes": self.recomputes, "key": self._key}


class LruCache:
    """按**容量**淘汰的缓存——对应 `_timeline_cache` 的语义（`popitem(last=False)`）。

    为什么不能拿 `PageCache` 顶替：TTL 与容量是两种不同的上限。一个按时间、一个按条数；
    用错会让「该留的被扔」（容量语义）或「满而不淘汰」（时间语义）。
    """

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("容量至少为 1")
        self.capacity = int(capacity)
        self._store: "OrderedDict[str, Any]" = OrderedDict()
        self.evictions = 0

    def get(self, key: str, default: Any = None) -> Any:
        if key not in self._store:
            return default
        self._store.move_to_end(key)   # 访问即变新
        return self._store[key]

    def put(self, key: str, value: Any) -> None:
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = value
        while len(self._store) > self.capacity:
            self._store.popitem(last=False)   # 淘汰最旧
            self.evictions += 1

    def __len__(self) -> int:
        return len(self._store)

    def stats(self) -> dict[str, int]:
        return {"size": len(self._store), "capacity": self.capacity, "evictions": self.evictions}


class FingerprintTtlCache:
    """**指纹 + 新鲜窗**双条件——对应 `_recent_cache`（`fingerprint` + `at` + 1 小时）。

    单个 `FingerprintCache` 会丢掉时间这一维：数据没变但缓存已经很久，就该重算
    （参考库可能被替换、行可能被删，指纹只覆盖了文件身份）。
    """

    def __init__(self, fingerprint: Callable[[], str], ttl_seconds: float = 3600.0,
                 *, clock: Callable[[], float] = time.time) -> None:
        self._fingerprint = fingerprint
        self.ttl = float(ttl_seconds)
        self._clock = clock
        self._key: str | None = None
        self._at = 0.0
        self._value: Any = None
        self.recomputes = 0

    def get(self, compute: Callable[[], Any] | None = None) -> Any:
        key = self._fingerprint()
        fresh = (self._key is not None and key == self._key
                 and self._clock() - self._at < self.ttl)
        if fresh:
            return self._value
        if compute is None:
            raise ValueError("首次或过期后需要 compute 回调")
        self._value = compute()
        self._key = key
        self._at = self._clock()
        self.recomputes += 1
        return self._value

    def stats(self) -> dict[str, Any]:
        return {"recomputes": self.recomputes, "key": self._key, "at": self._at}
