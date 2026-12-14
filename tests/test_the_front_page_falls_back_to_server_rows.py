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


def test_the_papers_column_has_a_server_fallback_of_the_same_filter(tmp_path, monkeypatch):
    from medradar.radar.front import _front_recent_papers

    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.executescript(
        """
        CREATE TABLE observation (observation_id TEXT, record_type TEXT, title TEXT, source_url TEXT,
            source TEXT, published_at TEXT, first_observed_at TEXT);
        CREATE TABLE admission_current (observation_id TEXT, tier TEXT);
        INSERT INTO observation VALUES ('o1', 'publication', 'A paper', 'https://doi.org/x',
            'crossref', '2026-12-14', datetime('now'));
        INSERT INTO observation VALUES ('o2', 'publication', 'Low tier paper', '',
            'crossref', '2026-12-14', datetime('now'));
        INSERT INTO admission_current VALUES ('o1', 'HIGH_RELEVANCE');
        INSERT INTO admission_current VALUES ('o2', 'LOW_RELEVANCE');
        """
    )
    connection.commit()
    connection.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    rows, total, error = _front_recent_papers(5)
    assert error == ""
    assert total == 1
    assert [row["title"] for row in rows] == ["A paper"]
    assert rows[0]["source"] == "crossref"
