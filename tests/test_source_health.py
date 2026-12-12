"""source_health.rows 的「说不了」分支：状态文件在但读不出任何源。

模块 docstring 明确：空表且无解释是本模块存在的理由要避免的失败模式。
这条测试守住「文件存在但 _collect 找不到 source_id」时返回 available=False
且 reason 非空，而不是 available=True、sources=[]。
"""

from __future__ import annotations

import json

from medradar.radar.source_health import rows


def test_rows_reports_unavailable_when_no_source_id(tmp_path):
    """状态文件里没有任何 source_id 时，必须说「说不了」，不能报 0 个源。"""
    state = tmp_path / "last.json"
    state.write_text(json.dumps({"generated_at": "2026-12-12T00:00:00Z", "probes": [{"status": "OK"}]}),
                     encoding="utf-8")
    payload = rows(state)
    assert payload["available"] is False, payload
    assert payload["sources"] == [], payload
    assert payload["reason"], payload


def test_rows_reports_unavailable_when_file_missing(tmp_path):
    """文件不存在时同样说「说不了」，reason 非空。"""
    payload = rows(tmp_path / "nope.json")
    assert payload["available"] is False, payload
    assert payload["reason"], payload
