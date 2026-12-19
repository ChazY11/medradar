"""2026-12-19：披露易「读不到」不能冒充「看过了，没有公告」。

`cninfo`（3a1ba10）与 `cn_media`（4f3c121）已修同一种病：扫描器吞掉错误、返回空列表、
`return 0`，链条于是记成 `ok=true found=0` 的健康运行。`scan_hkex.py` 是第三条中国车道，
也还留着这个形状——而且它**从不写台账**，所以 `source_state` 里连 `hkex_news` 这一行都没有，
健康页无话可说。

下面钉住四件事：分母（名单家数）、全失败非零退出且不写成功、部分失败留痕但不宣称成功、
读到了但没命中仍是成功。
"""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "ops" / "scan_hkex.py"
SOURCE_ID = "hkex_news"


def _load_scanner():
    ops = str(SCRIPT.parent)
    if ops not in sys.path:
        sys.path.insert(0, ops)
    spec = importlib.util.spec_from_file_location("scan_hkex_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _hkex_event(code: str = "00853", company: str = "微創醫療"):
    from medradar.intelligence.events.schema import Entity, Event, Evidence

    title = "微創醫療：建議收購目標公司股權"
    return Event(
        event_type="acquisition",
        title=title,
        summary="测试用",
        entities=[Entity(role="subject", name=company)],
        evidence=[Evidence(url="https://www1.hkexnews.hk/listedco/listconews/sehk/2026/1218/x.pdf",
                           source_type="hkex_news", published_at="2026-12-18T01:00:00+00:00",
                           quote=title)],
        event_date="2026-12-18",
        event_date_precision="day",
        source_published_at="2026-12-18T01:00:00+00:00",
        discovery_phase="live",
        status="completed",
        confidence=0.80,
        extra={"news_id": "202612180001", "stock_code": code, "language": "zh"},
    )


def test_every_company_failing_is_a_failure_not_a_zero_result_success(tmp_path, monkeypatch, capsys):
    module = _load_scanner()
    blocked = {code: "HKEX HTTP 503" for code in module.hkex.TARGETS}
    monkeypatch.setattr(module.hkex, "collect", lambda **kwargs: ([], dict(blocked)))

    store = tmp_path / "radar.db"
    assert module.main(["--store", str(store), "--days", "3"]) == 1, \
        "全部公司都失败时必须非零退出，链上的 step 才会记 ok=false / FAILED+1"
    out = capsys.readouterr().out
    assert "记一次失败" in out
    assert "503" in out, "失败原因要打印出来，不能看起来像「没有公告」"

    with sqlite3.connect(store) as connection:
        state = connection.execute(
            "SELECT consecutive_failures, last_success_check_at, last_failure_message"
            " FROM source_state WHERE source_id = ?", (SOURCE_ID,)).fetchone()
        failure_rows = connection.execute(
            "SELECT COUNT(*) FROM source_failure WHERE source = ?", (SOURCE_ID,)).fetchone()[0]
        # 全失败路径在写事件之前就返回了，intel_event 表可能还不存在——两者都等价于 0 条事件。
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
        event_rows = (connection.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]
                      if "intel_event" in tables else 0)
    assert state is not None, "源必须已经登记，否则失败计数无处可记"
    assert state[0] == 1, "连续失败要 +1，否则健康页仍然显示 OK"
    assert state[1] is None, "读不到就不能写 last_success_check_at"
    assert "503" in (state[2] or ""), "失败原因要留在台账上"
    assert failure_rows == 1, "一次运行记一条失败，不能按公司数把连续失败吹成 10"
    assert event_rows == 0, "全部失败时不能写出看似正常的观测/事件"


def test_a_healthy_run_with_no_matching_announcements_is_still_a_success(tmp_path, monkeypatch):
    """披露易读到了但标题都没命中（成功，0 条）≠ 披露易读不到（失败）。"""
    module = _load_scanner()
    monkeypatch.setattr(module.hkex, "collect", lambda **kwargs: ([], {}))

    store = tmp_path / "radar.db"
    assert module.main(["--store", str(store), "--days", "3"]) == 0

    with sqlite3.connect(store) as connection:
        state = connection.execute(
            "SELECT consecutive_failures, last_success_check_at"
            " FROM source_state WHERE source_id = ?", (SOURCE_ID,)).fetchone()
        failure_rows = connection.execute("SELECT COUNT(*) FROM source_failure").fetchone()[0]
    assert state is not None and state[0] == 0 and state[1], "读到了、只是没有命中，这是成功"
    assert failure_rows == 0


def test_a_partial_failure_still_stores_what_it_read_and_does_not_claim_full_success(
        tmp_path, monkeypatch, capsys):
    module = _load_scanner()
    codes = list(module.hkex.TARGETS)
    partial = {code: "HKEX HTTP 500" for code in codes[1:]}
    monkeypatch.setattr(module.hkex, "collect",
                        lambda **kwargs: ([_hkex_event(codes[0])], partial))

    store = tmp_path / "radar.db"
    assert module.main(["--store", str(store), "--days", "3"]) == 0, "有一家读到了就照常入库"

    out = capsys.readouterr().out
    assert "新增 1" in out

    with sqlite3.connect(store) as connection:
        state = connection.execute(
            "SELECT consecutive_failures, last_success_check_at"
            " FROM source_state WHERE source_id = ?", (SOURCE_ID,)).fetchone()
        event_rows = connection.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]
    assert event_rows == 1
    assert state is not None and state[0] == 1, "部分失败要留痕，不能被算成一次完整成功"
    assert state[1] is None, "部分失败不能把 last_success_check_at 写成本次"
