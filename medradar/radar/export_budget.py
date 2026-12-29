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
import os
import math
import tempfile
from pathlib import Path
from typing import Any, Callable

try:  # POSIX cross-process lock; Windows keeps the per-worker semaphore only.
    import fcntl
except ImportError:  # pragma: no cover - exercised on Windows CI
    fcntl = None  # type: ignore[assignment]

#: 导出类路径前缀。只挡这些，别的一律直通。
EXPORT_PREFIXES = ("/download",)

#: 同一时刻允许的导出数。1 是刻意的：这台机器的导出是 CPU 密集的，两个并行不会更快，只会让两个都慢。
MAX_CONCURRENT_EXPORTS = 1


class ExportBudget:
    """ASGI 中间件：限制同时进行的导出数量，超出的立刻得到 429。"""

    def __init__(self, app: Callable, *, limit: int = MAX_CONCURRENT_EXPORTS,
                 retry_after: int = 5, lock_path: str | Path | None = None,
                 cooldown_seconds: float = 5.0) -> None:
        self.app = app
        self._slots = threading.BoundedSemaphore(limit)
        self._limit = limit
        self._retry_after = retry_after
        self._active = 0
        self._lock = threading.Lock()
        self.refused = 0
        self.served = 0
        self._global_fds: list[int] = []
        self._cooldown_seconds = max(0.0, float(cooldown_seconds))
        if lock_path is None:
            configured = str(os.environ.get("MEDRADAR_EXPORT_LOCK_FILE") or "").strip()
            if configured:
                lock_path = Path(configured)
            else:
                uid = os.getuid() if hasattr(os, "getuid") else 0
                lock_path = Path(tempfile.gettempdir()) / f"medradar-export-{uid}.lock"
        self._lock_path = Path(lock_path) if str(lock_path) else None

    def _acquire_global(self) -> bool:
        """One export for the whole machine, even across uvicorn workers.

        The in-process semaphore allowed one export per worker, so a crawler
        rotating client IPs could occupy both CPU-heavy exports at once. A
        non-blocking flock is shared by every worker process (POSIX only).
        Lock-file errors fail open to the existing per-worker semaphore.
        """
        if fcntl is None or self._lock_path is None:
            return True
        try:
            try:
                fd = os.open(str(self._lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
                try:
                    os.utime(self._lock_path, (0, 0))
                except OSError:
                    pass
            except FileExistsError:
                fd = os.open(str(self._lock_path), os.O_RDWR)
        except OSError:
            return True
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        self._global_fds.append(fd)
        return True

    def _cooldown_remaining(self) -> float:
        if fcntl is None or self._lock_path is None or self._cooldown_seconds <= 0:
            return 0.0
        try:
            age = time.time() - self._lock_path.stat().st_mtime
        except OSError:
            return 0.0
        return max(0.0, self._cooldown_seconds - age)

    def _release_global(self, *, mark_cooldown: bool = True) -> None:
        if not self._global_fds:
            return
        fd = self._global_fds.pop()
        try:
            if fcntl is not None:
                if mark_cooldown and self._cooldown_seconds > 0 and self._lock_path is not None:
                    try:
                        os.utime(self._lock_path, None)
                    except OSError:
                        pass
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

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
            await self._refuse(send, active)
            return
        if not self._acquire_global():
            self._slots.release()
            with self._lock:
                self.refused += 1
                active = self._active or 1
            await self._refuse(send, active)
            return
        remaining = self._cooldown_remaining()
        if remaining > 0:
            self._release_global(mark_cooldown=False)
            self._slots.release()
            with self._lock:
                self.refused += 1
            await self._refuse_cooldown(send, remaining)
            return

        with self._lock:
            self._active += 1
        started = time.time()
        try:
            await self.app(scope, receive, send)
        finally:
            self._release_global()
            with self._lock:
                self._active -= 1
                self.served += 1
                _ = started
            self._slots.release()

    async def _refuse(self, send: Callable, active: int) -> None:
        body = (
            f"上一次导出还在跑（同时 {active} 个）。导出是现算的、每个要几秒 CPU，"
            f"这台机器的规则是一次只跑 {self._limit} 个——排队会让所有人都变慢，所以这里直接说不。\n"
            f"请在 {self._retry_after} 秒后重试；页面与 /healthz 不受影响。\n"
        ).encode("utf-8")
        await self._send_429(send, body, self._retry_after)

    async def _refuse_cooldown(self, send: Callable, remaining: float) -> None:
        wait = max(1, int(math.ceil(remaining)))
        body = (
            f"上一次导出刚刚完成，这台机器在两次重导出之间冷却 {self._cooldown_seconds:g} 秒，"
            "避免轮换 IP 持续占满 CPU。\n"
            f"请在 {wait} 秒后重试；页面与 /healthz 不受影响。\n"
        ).encode("utf-8")
        await self._send_429(send, body, wait)

    @staticmethod
    async def _send_429(send: Callable, body: bytes, retry_after: int | str) -> None:
        await send({"type": "http.response.start", "status": 429,
                    "headers": [(b"content-type", b"text/plain; charset=utf-8"),
                                (b"retry-after", str(retry_after).encode()),
                                (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": body})

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {"limit": self._limit, "active": self._active,
                    "served": self.served, "refused": self.refused}
