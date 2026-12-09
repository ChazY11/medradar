"""第 207 轮：`pages_router` 拆分的第 1 步——两层缓存先做成独立对象并单独测。

不先测就改进那个 2,216 行的函数，是这个文件反复出事的形状（第 182 轮 `esc` 的 NameError、
第 195 轮 `seen` 撞闭包，都是「改动进入了别人的作用域」）。所以顺序是：**先建、先测，再接线。**
"""
from __future__ import annotations

from medradar.radar.page_cache import FingerprintCache, PageCache


def test_page_cache_expires_by_ttl_and_counts_hits():
    now = [1000.0]
    cache = PageCache(ttl_seconds=60.0, clock=lambda: now[0])

    assert cache.get("a") is None          # 未命中
    cache.put("a", "hello")
    assert cache.get("a") == "hello"       # 命中
    now[0] += 61
    assert cache.get("a") is None          # 过期
    stats = cache.stats()
    assert stats["hits"] == 1 and stats["misses"] == 2 and stats["size"] == 0


def test_a_fingerprint_change_forces_a_recompute_even_without_time_passing():
    """按**数据身份**失效：数据不变就不重算，数据一变立刻重算——与过了多久无关。"""
    database = {"stamp": "v1", "rows": 10}
    cache = FingerprintCache(lambda: database["stamp"])
    calls = []

    def compute():
        calls.append(1)
        return database["rows"]

    assert cache.get(compute) == 10
    assert cache.get(compute) == 10
    assert len(calls) == 1, "数据没变不该重算"

    database["stamp"] = "v2"
    database["rows"] = 11
    assert cache.get(compute) == 11
    assert len(calls) == 2, "指纹变了必须重算"


def test_the_fingerprint_cache_refuses_to_run_without_a_builder():
    cache = FingerprintCache(lambda: "same")
    try:
        cache.get()
    except ValueError as error:
        assert "compute" in str(error)
    else:  # pragma: no cover
        raise AssertionError("没有 compute 时必须明确报错，而不是返回 None")
