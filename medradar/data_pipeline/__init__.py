"""DATA-001: continuous FDA source monitoring, change ledger and safe publication.

The package is intentionally dependency-free beyond the Python standard library and the
existing MedRadar product modules. It does not run inside the web process: the web process
only reads the active snapshot pointer and the read-only status database.

第 186 轮：**顶层不再急切导入。**
-------------------------------
实测（tc，2026-12-09）：`import medradar.data_pipeline.lock` 一句要 154 ms，而它只想要那把锁——
因为 Python 会先执行本文件，这里的三行导入把 `.pipeline` → `collector` → `openfda` → `urllib.request`
整条采集栈拖进来。下游受害最深的是 `medradar/radar/ledger.py`：188 ms 只是为了打开一本账。

同一轮核对了调用面：全仓没有任何地方写 `from medradar.data_pipeline import <名字>`，
所以这六个导出在导入时纯属开销。改成 PEP 562 惰性解析：名字照旧可用，取用时才导入。
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "PIPELINE_VERSION",
    "Pipeline",
    "PipelineError",
    "Settings",
    "changes_feed",
    "data_status",
]

#: 名字 → 子模块。**这张表就是本包的公开面**，新增导出必须登记在这里。
_LAZY = {
    "PIPELINE_VERSION": ".config",
    "Settings": ".config",
    "Pipeline": ".pipeline",
    "PipelineError": ".pipeline",
    "changes_feed": ".status_service",
    "data_status": ".status_service",
}


def __getattr__(name: str) -> Any:
    """按需导入：`medradar.data_pipeline.Pipeline` 第一次取用时才加载 `.pipeline`。"""
    target = _LAZY.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from importlib import import_module

    module = import_module(target, __name__)
    value = getattr(module, name)
    globals()[name] = value  # 缓存，避免第二次再走 __getattr__
    return value


def __dir__() -> list[str]:
    return sorted(__all__)
