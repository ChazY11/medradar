"""Generic-health newswire focus must follow the announcement, not incidental summary words."""
from __future__ import annotations

import sqlite3

import pytest

from medradar.intelligence.events.news_rss import _headline_subject, lead_events
from medradar.radar import research
from medradar.radar.event_focus import classify_event, contextual_device_signal


RAINFALL_TITLE = (
    "Rainfall Health Reveals $6 Million of New Revenue Opportunity for Almost Every Acute Care "
    "Hospital in the Country With the Launch of CMS CJR-X Mandate"
)
RAINFALL_SUMMARY = (
    "Impact Report released today shows 2,000+ acute-care hospitals have a pathway to generate up "
    "to 20% in new revenue for the orthopedic service line by transitioning to value-based care"
)


def test_reveals_is_a_headline_predicate_not_part_of_the_company_name():
    assert _headline_subject(RAINFALL_TITLE) == "Rainfall Health"
    event = lead_events([{
        "source_id": "news_prnews_health", "title": RAINFALL_TITLE,
        "link": "https://example.invalid/rainfall",
        "published": "2026-12-30T16:01:00+00:00", "summary": RAINFALL_SUMMARY,
    }])[0]
    assert event.entities[0].role == "subject"
    assert event.entities[0].name == event.entities[0].raw == "Rainfall Health"


@pytest.mark.parametrize(("title", "summary", "word"), [
    (RAINFALL_TITLE, RAINFALL_SUMMARY, "orthopedic"),
    ("DataSpring acquires Baton Health, uniting the nation's largest clinician dataset",
     "The acquisition adds automation and continuous monitoring to primary-source verification.", "monitor"),
    ("USAP Joins FTC in Seeking Court Approval of Final Settlement Terms",
     'U.S. Anesthesia Partners, Inc. ("USAP"), a leading provider of anesthesia care', "anesthes"),
    ("Team Novo and the University of Graz Launch Multi-Year Project On Professional Cycling Team",
     "Data show how glucose, insulin, and performance interact across whole seasons.", "glucose"),
])
def test_specialty_and_physiology_words_only_in_summary_do_not_make_generic_pr_core(title, summary, word):
    event = {"source_id": "news_prnews_health", "event_type": "product_launch",
             "title": title, "summary": summary}
    assert contextual_device_signal(title, summary) == ""
    assert classify_event(event) == {
        "focus": "off_topic", "reason": "generic_newswire_without_device_signal",
    }


def test_same_weak_terms_still_count_in_the_headline_or_when_a_strong_signal_is_present():
    # The headline itself names the monitoring scale; the ambiguous word is allowed there.
    title = "Transtek Launches TeleRPM Scale Gen 3 to Support Remote Weight Monitoring"
    assert contextual_device_signal(title, "") == "monitor"
    assert classify_event({"source_id": "news_prnews_health", "title": title})["focus"] == "core"
    # Weak summary word does not veto an independent strong device signal in the headline.
    strong = "Medtronic launches a new glucose sensor with a catheter-based interface"
    result = classify_event({"source_id": "news_prnews_health", "title": strong})
    assert result["focus"] == "core" and result["reason"].startswith("device_signal:")
    # Strong terms in summary remain accepted when the title itself is terse.
    terse = "Carestream launches DRX-Compass OTC with Auto Positioning"
    summary = "The motorized X-ray tube supports auto-positioning in digital radiography rooms."
    assert contextual_device_signal(terse, summary) == "x-ray"
    assert classify_event({"source_id": "news_prnews_health", "title": terse,
                           "summary": summary}) == {"focus": "core", "reason": "device_signal:x-ray"}


def test_data_privacy_notice_from_an_imaging_center_is_not_a_device_announcement():
    event = {
        "source_id": "news_prnews_health", "event_type": "licensing",
        "title": "THE MEDICAL IMAGING PARTNERSHIP DBA PRECISION IMAGING CENTER NOTICE OF DATA PRIVACY EVENT",
        "summary": "Notice about a data privacy event and affected individuals.",
    }
    assert classify_event(event) == {
        "focus": "off_topic", "reason": "generic_newswire_administrative_notice",
    }


def test_curated_and_direct_company_feeds_are_not_weakened_or_filtered():
    # Curated device/regulatory sources remain core without lexical gating.
    fda = classify_event({"source_id": "openfda_recall", "title": "Ventilator correction",
                          "summary": "orthopedic service line"})
    assert fda == {"focus": "core", "reason": "curated_source"}
    direct = classify_event({"source_id": "ir_medtronic", "title": "Medtronic announces a study",
                             "summary": "orthopedic service line"})
    assert direct == {"focus": "core", "reason": "curated_source"}
    # A strong device word in the summary still carries a terse headline held by a mixed feed.
    assert contextual_device_signal("Medtronic completes acquisition of Contego Medical",
                                    "expanding carotid therapies") == "carotid"


def test_research_refresh_skips_the_summary_noise_but_keeps_a_terse_xray_device_launch(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    research.ensure_research_tables(db)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, title TEXT, summary TEXT)")
    carestream_title = "Carestream Healthcare International Launches NEW DRX-Compass OTC with Auto Positioning."
    carestream_summary = (
        "In Digital Radiography rooms, auto positioning uses a motorized X-ray tube and detector."
    )
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?)", [
        ("ev_rainfall", "news_prnews_health", RAINFALL_TITLE, RAINFALL_SUMMARY),
        ("ev_privacy", "news_prnews_health",
         "THE MEDICAL IMAGING PARTNERSHIP DBA PRECISION IMAGING CENTER NOTICE OF DATA PRIVACY EVENT", ""),
        ("ev_carestream", "news_prnews_health", carestream_title, carestream_summary),
    ])
    for stamp, subject in (
        ("2026-12-01T00:00:00+00:00", "ev_rainfall"),
        ("2026-12-02T00:00:00+00:00", "ev_privacy"),
        ("2026-12-03T00:00:00+00:00", "ev_carestream"),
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
    result = research.refresh_reports(db, "unused.db", limit=10, oldest_first=True)
    assert result["candidates"] == 1 and result["regenerated"] == 1 and result["failed"] == 0
    assert called == ["ev_carestream"]
