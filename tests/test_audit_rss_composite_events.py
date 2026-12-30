"""The composite-event audit is read-only and separates mixed-article candidates from legitimate merges."""
from __future__ import annotations

import json
import sqlite3

from medradar.intelligence.events.store import EventStore
from tools.ops import audit_rss_composite_events as audit_tool


def _quote(n):
    return {"url": f"https://example.invalid/article-{n}", "source_type": "media_rss",
            "quote": f"Different company number {n} launches a product {n}"}


def _insert(db, event_id, source, title, subjects, evidence, extra=None):
    con = sqlite3.connect(str(db))
    try:
        con.execute(
            "INSERT INTO intel_event(event_id,event_type,status,title,first_detected_at,source_id,"
            "entities_json,evidence_json,extra_json,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (event_id, "product_launch", "unknown", title, "2026-12-08T00:00:00+00:00", source,
             json.dumps([{"name": n, "role": "subject", "raw": n} for n in subjects]),
             json.dumps(evidence), json.dumps(extra or {}), "2026-12-08T01:00:00+00:00"))
        con.commit()
    finally:
        con.close()


def _fixture(tmp_path):
    db = tmp_path / "radar.db"
    with EventStore(db):
        pass
    _insert(db, "ev_bad", "news_prnews_health", "J&J launches Monarch robotic platform", ["SomnoMed Announces Global Commercial"],
            [_quote(1), _quote(2), {"url": "https://example.invalid/jj", "quote": "J&J launches Monarch robotic platform"}],
            {"feed": "news_medtechdive"})
    _insert(db, "ev_same_subject", "news_prnews_health", "Acme launches Monitor", ["Acme"],
            [{"url": "https://example.invalid/a1", "quote": "Acme launches Monitor"},
             {"url": "https://example.invalid/a2", "quote": "Acme launches Monitor, second edition"}])
    _insert(db, "ev_one_quote", "news_prnews_health", "Johnson & Johnson receives FDA approval", ["Johnson"],
            [{"url": "https://example.invalid/j1", "quote": "Johnson & Johnson receives FDA approval"},
             {"url": "https://example.invalid/j2", "quote": "Johnson & Johnson receives FDA approval"}])
    _insert(db, "ev_decorated_no_subject", "news_mpo", "MPO Magazine：An article title", [], [_quote(8), _quote(9)])
    _insert(db, "ev_official_out_of_scope", "openfda_recall", "Unrelated official title", ["Some other name"], [_quote(3), _quote(4)])
    return db


def test_only_multiquote_subject_title_contradiction_is_a_candidate_and_db_bytes_stay_unchanged(tmp_path):
    db = _fixture(tmp_path)
    before = db.read_bytes()
    result = audit_tool.audit(db)
    assert db.read_bytes() == before
    assert result["mode"] == "read-only" and result["db_written"] is False
    assert result["scanned_events"] == 4, "only news_*/ir_*; official recall is outside scope"
    assert result["advisory_subject_missing_from_title"] == 1
    assert result["review_candidate_count"] == 1
    c = result["review_candidates"][0]
    assert c["event_id"] == "ev_bad" and c["subjects"] == ["SomnoMed Announces Global Commercial"]
    assert (c["evidence_count"], c["unique_urls"], c["unique_quotes"]) == (3, 3, 3)
    assert c["stored_feed"] == "news_medtechdive"
    assert "not a total count" in result["boundary"]


def test_cli_json_reports_candidates_without_write_option(tmp_path, capsys):
    db = _fixture(tmp_path)
    assert audit_tool.main(["--db", str(db), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["review_candidate_count"] == 1 and payload["db_written"] is False
