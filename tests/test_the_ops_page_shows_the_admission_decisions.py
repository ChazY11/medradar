"""R39: /ops 上的「准入判定」块 —— 进了事件流 / 复核 / 被挡，以及被挡的原因."""
from __future__ import annotations

import json
import sqlite3
import sys

sys.path.insert(0, ".")
from medradar.radar.pages import _admission_block  # noqa: E402


def _ledger(root):
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        "CREATE TABLE admission_current (observation_id TEXT, admission_version TEXT,"
        " decision TEXT, tier TEXT, reasons TEXT);")
    connection.execute("INSERT INTO admission_current VALUES (?,?,?,?,?)",
                       ("o1", "v1", "FEED", "HIGH_RELEVANCE", "[]"))
    connection.execute("INSERT INTO admission_current VALUES (?,?,?,?,?)",
                       ("o2", "v1", "EXCLUDED", "LOW_RELEVANCE",
                        json.dumps(["no monitoring-technology signal"])))
    connection.execute("INSERT INTO admission_current VALUES (?,?,?,?,?)",
                       ("o3", "v1", "REVIEW", "NEEDS_REVIEW", "[]"))
    connection.commit()
    connection.close()


def test_it_shows_the_three_decisions_with_chinese_labels(tmp_path):
    _ledger(tmp_path)
    html = _admission_block(str(tmp_path))
    assert "准入判定" in html
    assert "进事件流（FEED） 1" in html
    assert "进复核队列（REVIEW） 1" in html
    assert "被挡（EXCLUDED） 1" in html
    assert "高相关（HIGH_RELEVANCE） 1" in html
    assert "no monitoring-technology signal" in html


def test_a_missing_ledger_returns_an_empty_block(tmp_path):
    assert _admission_block(str(tmp_path)) == ""
