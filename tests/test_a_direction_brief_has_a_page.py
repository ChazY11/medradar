"""Round 731 (R12): the R&D-direction briefs on a page, and the two things a reader must be able to check.

A brief that says "3 items are relevant to patient monitoring" is unfalsifiable unless the reader can see
**which words decided it** and **where each item came from**. Both travel with the page: the words under
every block, the source link in every row.

The empty state is part of the product, not an edge case: "this window matched nothing" and "this field did
not change" are different sentences, and the page must print the first one. Measured 2026-12-11, the
30-day window had 2 patient-monitoring matches in 319 events, so most reads of a 7-day window will be
empty - a page that looks broken in its normal state is a broken page.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.specialties import SPECIALTIES
from medradar.radar.watch_pages import detail_body, index_body


def _day(days_ago: int) -> str:
    """A date inside any 7-day window, however long after this file was written.

    The rows below used to carry the literal dates ``2026-12-09`` / ``2026-12-10`` measured on
    2026-12-11; ten days later the window no longer contained them and two tests went red for a
    reason that said nothing about the page. Relative dates pin the same behaviour forever.
    """
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).date().isoformat()


def _ledger(tmp_path: Path, rows: list[tuple[str, str, str]]) -> Path:
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(str(path))
    connection.execute(
        "CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, event_type TEXT, title TEXT,"
        " event_date TEXT, first_detected_at TEXT, source_id TEXT, importance REAL,"
        " confidence REAL, evidence_json TEXT)")
    for index, (event_type, title, date) in enumerate(rows):
        connection.execute(
            "INSERT INTO intel_event VALUES(?,?,?,?,?,?,?,?,?)",
            (f"e{index}", event_type, title, date, f"{date}T00:00:00+00:00", "openfda_510k", 0.9, 0.8,
             '[{"url": "https://example.test/doc"}]'))
    connection.commit()
    connection.close()
    return path


def test_the_index_shows_every_direction_with_its_count_and_its_words(tmp_path):
    ledger = _ledger(tmp_path, [("regulatory_approval", "Masimo SedLine Sedation Monitor", _day(1))])
    body = index_body(str(ledger), days=7)
    for specialty in SPECIALTIES:
        assert specialty.label in body, specialty.key
        assert specialty.words[0] in body, "the words that decided the match must be on the page"
    assert "1 条" in body


def test_an_empty_window_says_matched_nothing_not_no_change(tmp_path):
    ledger = _ledger(tmp_path, [("procurement_award", "A hospital bought syringes", _day(1))])
    body = index_body(str(ledger), days=7)
    assert "没有匹配到" in body
    assert "不是「这个方向没有变化」" in body or "不是「这个方向没有变化」" in body.replace("\n", "")


def test_a_detail_page_names_the_words_and_links_the_source(tmp_path):
    ledger = _ledger(tmp_path, [
        ("regulatory_approval", "Medtronic Resolute Onyx Coronary Stent", _day(2)),
        ("regulatory_approval", "Masimo SedLine Sedation Monitor", _day(1)),
    ])
    body = detail_body(str(ledger), "cardiovascular", days=7)
    assert body is not None
    assert "Resolute Onyx" in body
    assert "Masimo" not in body, "a monitoring device must not appear in the cardiovascular brief"
    assert "https://example.test/doc" in body
    assert "判定词表" in body


def test_a_detail_page_for_an_unknown_direction_returns_none_so_the_route_can_404(tmp_path):
    ledger = _ledger(tmp_path, [])
    assert detail_body(str(ledger), "not_a_specialty", days=7) is None


def test_the_detail_page_does_not_call_matching_importance(tmp_path):
    ledger = _ledger(tmp_path, [
        ("regulatory_approval", "Medtronic Resolute Onyx Coronary Stent", _day(2))])
    body = detail_body(str(ledger), "cardiovascular", days=7) or ""
    assert "不把「匹配到」当作「重要」" in body
