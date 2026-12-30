"""Measured 2026-12-30: J&J pharma releases must not become automatic device dossiers.

Production ir_jnj had three event-research tasks. Two were TALVEY/DARZALEX oncology drug
approvals; their DONE reports listed J&J device PMA/MDR rows as company background. The
third was MONARCH urology, a real robotic/endoscopic device platform. The existing focus
gate only covered generic newswires, so mixed-topic corporate IR bypassed both enqueue and
the 30-minute refresh rotation.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from medradar.radar import research
from medradar.radar.event_focus import classify_event, is_mixed_focus_source
from medradar.radar.research_tasks import candidates, is_medtech_strategic_event


PHARMA_TITLE = (
    "Johnson & Johnson receives FDA approval for TALVEY (talquetamab-tgvs) plus "
    "DARZALEX FASPRO (daratumumab and hyaluronidase-fihj), the first and only "
    "GPRC5D-targeted regimen"
)
PHARMA_SUMMARY = (
    "Approval based on Phase 3 results where TALVEY plus DARZALEX FASPRO significantly "
    "reduced the risk of disease progression or death compared to standard of care."
)
DEVICE_TITLE = (
    "Johnson & Johnson Launches MONARCH Platform for Urology in the U.S.; "
    "First Commercial Cases Completed"
)
DEVICE_SUMMARY = (
    "The MONARCH Platform for Urology is the first integrated flexible robotic platform "
    "for endourology, cleared to provide both endoscopic and percutaneous access to the "
    "urinary tract; commercial cases were performed at UCI Health."
)


def _event(event_id: str, source: str, etype: str, title: str, summary: str,
           importance: float = 0.35) -> tuple:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    day = now.date().isoformat()
    return (
        event_id, etype, title, summary, day, now.isoformat(), importance, 0.8,
        source, json.dumps([{"name": "Johnson & Johnson", "role": "subject"}]),
        "[]", json.dumps({"feed": source}), now.isoformat(),
    )


def _event_db(tmp_path) -> str:
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT,"
        " event_date TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
        " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)"
    )
    rows = [
        _event("ev_pharma", "ir_jnj", "product_launch", PHARMA_TITLE, PHARMA_SUMMARY),
        _event("ev_monarch", "ir_jnj", "product_launch", DEVICE_TITLE, DEVICE_SUMMARY),
        _event("ev_abbott", "ir_abbott", "product_launch",
               "Abbott receives FDA approval for next-generation Amulet 360 device", ""),
        _event("ev_noise", "news_prnews_health", "product_launch",
               "Mutual of America Foundation Announces Winners of the 2026 Community Partnership Award", ""),
        _event("ev_contego", "news_prnews_health", "acquisition",
               "Medtronic completes acquisition of Contego Medical, expanding leadership in "
               "next-generation carotid therapies", "", importance=0.7),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return str(path)


def test_mixed_focus_classification_rejects_drug_but_keeps_monarch_device():
    assert is_mixed_focus_source("ir_jnj")
    assert not is_mixed_focus_source("ir_abbott")
    drug = classify_event({"source_id": "ir_jnj", "event_type": "product_launch",
                           "title": PHARMA_TITLE, "summary": PHARMA_SUMMARY})
    device = classify_event({"source_id": "ir_jnj", "event_type": "product_launch",
                             "title": DEVICE_TITLE, "summary": DEVICE_SUMMARY})
    assert drug == {"focus": "off_topic", "reason": "mixed_focus_source_without_device_signal"}
    assert device["focus"] == "core" and device["reason"].startswith("device_signal:")
    curated = classify_event({"source_id": "ir_abbott", "title": "Abbott update"})
    assert curated == {"focus": "core", "reason": "curated_source"}


def test_enqueue_candidates_reject_jnj_pharma_and_keep_monarch_and_curated_ir():
    drug = {"source_id": "ir_jnj", "event_type": "product_launch", "importance": 0.35,
            "title": PHARMA_TITLE, "summary": PHARMA_SUMMARY}
    device = {"source_id": "ir_jnj", "event_type": "product_launch", "importance": 0.35,
              "title": DEVICE_TITLE, "summary": DEVICE_SUMMARY}
    assert is_medtech_strategic_event(drug) is False
    assert is_medtech_strategic_event(device) is True
    assert is_medtech_strategic_event({"source_id": "ir_abbott", "event_type": "product_launch",
                                       "importance": 0.35, "title": "Abbott device update"}) is True
    # Old research_tasks used raw substring matching: "partnership" contained the short signal "hip".
    assert is_medtech_strategic_event(
        {"source_id": "news_prnews_health", "event_type": "product_launch", "importance": 0.35,
         "title": "Mutual of America Foundation Announces Winners of the 2026 Community Partnership Award"}
    ) is False
    # A real Medtronic device acquisition must stay: carotid is the device-domain signal, not "hip"
    # inside "leadership".
    assert is_medtech_strategic_event(
        {"source_id": "news_prnews_health", "event_type": "acquisition", "importance": 0.7,
         "title": "Medtronic completes acquisition of Contego Medical, expanding leadership in "
                  "next-generation carotid therapies"}
    ) is True


def test_candidates_enqueue_monarch_but_not_the_jnj_drug_release(tmp_path):
    found = candidates(_event_db(tmp_path), limit=20, since_days=90, include_strategic=True)
    mapping = {item["subject"]: item for item in found}
    assert "ev_pharma" not in mapping
    assert "ev_noise" not in mapping
    assert "ev_monarch" in mapping and mapping["ev_monarch"]["kind"] == "event_research"
    assert "ev_abbott" in mapping and mapping["ev_abbott"]["kind"] == "event_research"
    assert "ev_contego" in mapping and mapping["ev_contego"]["kind"] == "event_research"


def test_refresh_rotation_skips_off_topic_event_subjects(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    research.ensure_research_tables(db)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, title TEXT, summary TEXT)")
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?)", [
        ("ev_pharma", "ir_jnj", PHARMA_TITLE, PHARMA_SUMMARY),
        ("ev_monarch", "ir_jnj", DEVICE_TITLE, DEVICE_SUMMARY),
        ("ev_generic_noise", "news_prnews_health", "Foundation announces community award", ""),
        ("ev_partnership_noise", "news_prnews_health",
         "Foundation Announces Winners of the 2026 Community Partnership Award", ""),
    ])
    for stamp, subject in (
        ("2026-12-01T00:00:00+00:00", "ev_pharma"),
        ("2026-12-02T00:00:00+00:00", "ev_generic_noise"),
        ("2026-12-03T00:00:00+00:00", "ev_monarch"),
        ("2026-12-04T00:00:00+00:00", "ev_partnership_noise"),
    ):
        con.execute(
            "INSERT INTO research_report(report_id, task_id, kind, subject, title, generated_at,"
            " sections, facts_count, gaps_count, evidence_count) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (f"event:{subject}:old", None, "event", subject, subject, stamp, "[]", 0, 0, 0),
        )
    con.commit()
    con.close()
    called = []

    def fake_event_research(radar_db, reference_db, subject, *, title=""):
        called.append(subject)
        return research.ResearchRecord(subject=subject, title=title, sections=[])

    monkeypatch.setattr(research, "event_research", fake_event_research)
    first = research.refresh_reports(db, "unused.db", limit=1, oldest_first=True)
    assert first["candidates"] == 1 and first["regenerated"] == 1 and first["failed"] == 0
    assert called == ["ev_monarch"]
    full = research.refresh_reports(db, "unused.db", limit=25, oldest_first=True)
    assert full["failed"] == 0 and called == ["ev_monarch", "ev_monarch"]
    explicit = research.refresh_reports(db, "unused.db", limit=25, subject="ev_pharma")
    assert explicit["candidates"] == 0 and explicit["regenerated"] == 0 and explicit["failed"] == 0
