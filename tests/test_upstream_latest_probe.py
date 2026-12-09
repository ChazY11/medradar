"""第 216 轮：用「上游最新」把「没数据」和「没跟上」分开。

ENG-215 实测：`openfda_510k` 判 DEGRADED（10 天），而上游 `decision_date` 最新也是 2026-11-29，
我们库里同样是 2026-11-29——**追平了**，只是上游自己没有更新。现在的判定拿墙上的钟比，批量发布的源必然误报。

工具只问上游要**一条**最新记录，写进 `<radar>/cache/upstream_latest.json`。
"""
from __future__ import annotations

from pathlib import Path
import importlib.util
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def _module():
    spec = importlib.util.spec_from_file_location("upstream_latest", ROOT / "tools" / "ops" / "upstream_latest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_both_upstream_date_shapes_become_iso():
    """上游有两种形状：`2026-11-29` 与 `20261129`（MAUDE 就是后者）。"""
    module = _module()
    assert module._normalise("20261129") == "2026-11-29"
    assert module._normalise("2026-11-29T00:00:00") == "2026-11-29"


def test_a_failure_is_recorded_as_a_reason_not_as_an_empty_success():
    """探测失败必须留下原因（HTTP 500 与「上游 0 条」是不同的两件事）。"""
    module = _module()
    with tempfile.TemporaryDirectory() as directory:
        state = {"x": {"at": "t", "latest": None, "note": "HTTP 500"}}
        assert module.save(state, directory) is True
        back = module.load(directory)
    assert back["x"]["latest"] is None
    assert back["x"]["note"] == "HTTP 500"


def test_only_sources_with_a_verifiable_probe_are_listed():
    """加源的门槛：`limit=1&sort=<字段>:desc` 必须真能返回最新记录。"""
    module = _module()
    assert "openfda_510k" in module.PROBES and "openfda_pma" in module.PROBES
    for source_id, (url, field) in module.PROBES.items():
        assert "limit=1" in url, f"{source_id} 必须只要一条"
        assert "sort=" in url, f"{source_id} 必须按字段倒序"
        assert field, f"{source_id} 必须声明日期字段"
