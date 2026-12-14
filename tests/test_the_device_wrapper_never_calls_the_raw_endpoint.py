"""The `/device` wrapper must go through the argument resolver — checked without importing anything.

The behaviour test needs fastapi (the whole `medradar.radar` package imports it), so it skips in the offline
suite. This one reads the source as text, which runs everywhere, and pins the single line whose absence put
`/device` and `/lineage` at 500 in production:

    result = original(query=query, q=q, limit=limit, from_=from_, alias=alias)

`original`'s parameters are FastAPI declarations; calling it with only some of them leaves the rest holding
`Query(...)` objects, and `pages.py` then formats one into a cache key (`TypeError: 'Query' object is not
iterable`). Every call must go through `call_endpoint`, which resolves declarations to their defaults.
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "medradar" / "radar" / "lineage_display.py").read_text(encoding="utf-8")


def test_the_wrapper_never_calls_the_raw_endpoint_again():
    assert "result = original(" not in SOURCE, "包装器不许直接调用原端点（会把 Query 哨兵传进去）"


def test_both_branches_use_the_resolver():
    calls = re.findall(r"result = (call_endpoint|original)\(original,", SOURCE)
    assert calls, "找不到调用点"
    assert set(calls) == {"call_endpoint"}, f"仍有未走解析器的分支：{calls}"


def test_the_helper_lives_outside_the_fastapi_dependent_module():
    """解析器必须住在不 import fastapi 的模块里，否则离线套件测不到它。"""
    helper = (ROOT / "medradar" / "radar" / "endpoint_args.py").read_text(encoding="utf-8")
    # 只查导入行：文档字符串里说明「为什么不能 import fastapi」是必要的注释，不算违规。
    import_lines = [line.strip() for line in helper.splitlines()
                    if line.strip().startswith(("import ", "from "))]
    assert not any("fastapi" in line.lower() for line in import_lines), import_lines
    assert "def call_endpoint(" in helper
