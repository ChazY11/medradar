"""R37: 首页事件栏的服务端兜底 —— JS 没跑时也能看到最近 5 条."""
from __future__ import annotations

import json
import sqlite3
import sys

sys.path.insert(0, ".")
from medradar.radar.front import _front_recent_events  # noqa: E402


def _ledger(root):
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        "CREATE TABLE intel_event (title TEXT, event_type TEXT, event_date TEXT,"
        " first_detected_at TEXT, source_id TEXT, evidence_json TEXT);")
    connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                       ("Medtronic acquires Contego", "acquisition", "2026-12-14",
                        "2026-12-14T09:00:00+00:00", "news_x",
                        json.dumps([{"url": "https://example.test/a"}])))
    connection.commit()
    connection.close()


def test_it_reads_the_newest_events_with_a_chinese_label(tmp_path, monkeypatch):
    _ledger(tmp_path)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    rows, error = _front_recent_events(5)
    assert error == ""
    assert len(rows) == 1
    assert rows[0]["title"] == "Medtronic acquires Contego"
    assert rows[0]["label"] == "并购"
    assert rows[0]["url"] == "https://example.test/a"


def test_a_missing_ledger_returns_an_error_not_a_crash(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    rows, error = _front_recent_events(5)
    assert rows == []
    assert error
