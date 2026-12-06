"""导出接口的并发闸门：一次只跑一个，其余立刻说不。

为什么需要它（硬化工期第 3 轮，H-12）
------------------------------------
实测 2026-12-07：一个 device 导出本身要 **6.9–9.7 秒**（19 KB 的响应），单独跑时 `/healthz` 仍是 0.03 秒——
导出本身没有把事件循环堵死。真正把站点拖垮的是**堆积**：爬虫同时拉十几条导出，每条 10–30 秒，
排在后面的请求于是变成 35 秒、90 秒、直到连接被砍，读者看到 502。

串行化 + 快速拒绝，比"让每个请求都排着"诚实：
* 第一个导出照常跑（它是正常使用）；
* 同时进来的第二个**立刻**收到 429 与 `Retry-After`，带一句话说清"上一次导出还在跑"——而不是陪着等 60 秒；
* 闸门只挡导出类路径（`/download`），页面、`/healthz`、API 一律不经过它。

不做的事：不杀已在跑的导出（Python 线程杀不掉，假装能杀就是撒谎）；不缓存响应（导出内容依赖库状态，
缓存会让"文件里的数"与"页面上的数"在某段时间里不一致，那正是本仓库最不能接受的那类错误）。
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable

#: 导出类路径前缀。只挡这些，别的一律直通。
EXPORT_PREFIXES = ("/download",)

#: 同一时刻允许的导出数。1 是刻意的：这台机器的导出是 CPU 密集的，两个并行不会更快，只会让两个都慢。
MAX_CONCURRENT_EXPORTS = 1


class ExportBudget:
    """ASGI 中间件：限制同时进行的导出数量，超出的立刻得到 429。"""

    def __init__(self, app: Callable, *, limit: int = MAX_CONCURRENT_EXPORTS,
                 retry_after: int = 5) -> None:
        self.app = app
        self._slots = threading.BoundedSemaphore(limit)
        self._limit = limit
        self._retry_after = retry_after
        self._active = 0
        self._lock = threading.Lock()
        self.refused = 0
        self.served = 0

    @staticmethod
    def _is_export(path: str) -> bool:
        return any(path.startswith(prefix) for prefix in EXPORT_PREFIXES)

    async def __call__(self, scope: dict[str, Any], receive: Callable, send: Callable) -> None:
        if scope.get("type") != "http" or not self._is_export(str(scope.get("path") or "")):
            await self.app(scope, receive, send)
            return

        if not self._slots.acquire(blocking=False):
            with self._lock:
                self.refused += 1
                active = self._active
            body = (
                f"上一次导出还在跑（同时 {active} 个）。导出是现算的、每个要几秒 CPU，"
                f"这台机器的规则是一次只跑 {self._limit} 个——排队会让所有人都变慢，所以这里直接说不。\n"
                f"请在 {self._retry_after} 秒后重试；页面与 /healthz 不受影响。\n"
            ).encode("utf-8")
            await send({"type": "http.response.start", "status": 429,
                        "headers": [(b"content-type", b"text/plain; charset=utf-8"),
                                    (b"retry-after", str(self._retry_after).encode()),
                                    (b"cache-control", b"no-store")]})
            await send({"type": "http.response.body", "body": body})
            return

        with self._lock:
            self._active += 1
        started = time.time()
        try:
            await self.app(scope, receive, send)
        finally:
            with self._lock:
                self._active -= 1
                self.served += 1
                _ = started
            self._slots.release()

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {"limit": self._limit, "active": self._active,
                    "served": self.served, "refused": self.refused}
