"""Round183: SEC explicit-biopharma acquisitions must not mint device dossiers.

Measured production 2026-12-30 R181: 83 DONE SEC event-research tasks, 68 acquisition.
Ambrx/J&J and peers attached unrelated J&J Surgical Vision PMAs/Ethicon recall; SPR,
Shockwave and sparse Firefly Bio must remain. The gate uses explicit wording only.
"""
from __future__ import annotations

import sqlite3

from medradar.radar import research
from medradar.radar.event_focus import classify_event
from medradar.radar.research_tasks import is_medtech_strategic_event

PHARMA = [
    ("Halda", "Johnson & Johnson 完成收购 Halda Therapeutics",
     "Halda Therapeutics, a clinical-stage biotechnology company developing oral therapies for solid tumors."),
    ("YellowJersey", "Johnson & Johnson 完成收购 Yellow Jersey",
     "The acquisition secures rights to NM26, an investigational bispecific antibody for atopic dermatitis."),
    ("IntraCellular", "Johnson & Johnson 完成收购 Intra-Cellular",
     "Intra-Cellular, a biopharmaceutical company focused on therapeutics for central nervous system disorders."),
    ("Ambrx", "Johnson & Johnson 完成收购 Ambrx Biopharma",
     "Ambrx, a clinical-stage biopharmaceutical company developing antibody drug conjugates (ADCs)."),
    ("Proteologix", "Johnson & Johnson 完成收购 Proteologix",
     "Proteologix, a privately held biotechnology company focused on bispecific antibodies."),
]


def _ev(source, event_type, title, summary=""):
    return {"source_id": source, "event_type": event_type, "title": title, "summary": summary}


def test_explicit_biopharma_sec_acquisitions_are_off_topic():
    for name, title, summary in PHARMA:
        verdict = classify_event(_ev("sec_edgar", "acquisition", title, summary))
        assert verdict == {"focus": "off_topic", "reason": "sec_biopharma_only_acquisition_without_device_signal"}, name


def test_malformed_by_the_company_target_is_off_topic():
    verdict = classify_event(_ev("sec_edgar", "acquisition", "Johnson & Johnson 收购 by the Company",
                                 "because it was acquired by the Company in a purchase business combination"))
    assert verdict == {"focus": "off_topic", "reason": "malformed_sec_acquisition_target"}


def test_device_deals_and_sparse_sec_records_stay_core():
    kept = [
        ("Medtronic 收购 SPR Therapeutics", "On July 16, 2026, the Company acquired all outstanding equity of SPR Therapeutics, Inc."),
        ("Johnson & Johnson 收购 Shockwave Medical Inc", "On May 31, 2024, the Company acquired all the outstanding shares of Shockwave Medical Inc."),
        ("Johnson & Johnson 完成收购 V-Wave Ltd", "V-Wave, a company focused on innovative treatment options for patients with heart failure."),
        ("Johnson & Johnson 完成收购 Firefly Bio", "Firefly Bio On July 29, 2026, the Company completed the acquisition of Firefly Bio, Inc."),
        ("Lantheus 收购 from Life Molecular Imaging", "The Company acquired an imaging diagnostic system and catheter."),
        # Production Lantheus has "Life Molecular Imaging" in its name, which triggers the
        # existing imaging device signal before any negative marker. Keep it for human review.
        ("Lantheus 收购 from Life Molecular Imaging",
         "The Company acquired an asset from Life Molecular Imaging, a clinical-stage radiotherapeutic and radiodiagnostic pair."),
    ]
    for title, summary in kept:
        verdict = classify_event(_ev("sec_edgar", "acquisition", title, summary))
        assert verdict["focus"] == "core", (title, verdict)
    # A device signal wins even if the target prose also carries a pharma marker.
    mixed = classify_event(_ev("sec_edgar", "acquisition", "Acme buys BioTarget",
                               "biotechnology company whose implantable sensor is FDA cleared"))
    assert mixed["focus"] == "core" and mixed["reason"].startswith("device_signal:")
    # Only acquisitions are affected; a licencing filing from the same curated feed remains core.
    other = classify_event(_ev("sec_edgar", "licensing", "Acme licenses antibody programme"))
    assert other == {"focus": "core", "reason": "curated_source"}


def test_strategic_candidate_gate_uses_the_same_rule():
    for _, title, summary in PHARMA:
        event = _ev("sec_edgar", "acquisition", title, summary)
        event["importance"] = 0.55
        assert is_medtech_strategic_event(event) is False
    device = {"source_id": "sec_edgar", "event_type": "acquisition", "importance": 0.55,
              "title": "Medtronic 收购 SPR Therapeutics", "summary": "acquired all outstanding equity"}
    assert is_medtech_strategic_event(device) is True
    imaging_named = {"source_id": "sec_edgar", "event_type": "acquisition", "importance": 0.55,
                     "title": "Lantheus 收购 from Life Molecular Imaging",
                     "summary": "acquired from Life Molecular Imaging a clinical-stage radiotherapeutic and radiodiagnostic pair"}
    assert is_medtech_strategic_event(imaging_named) is True


def test_refresh_skips_off_topic_sec_and_regenerates_device_and_sparse_controls(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    research.ensure_research_tables(db)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, event_type TEXT, title TEXT, summary TEXT)")
    rows = [
        ("ev_sec_ambrx", "sec_edgar", "acquisition", PHARMA[3][1], PHARMA[3][2]),
        ("ev_sec_malformed", "sec_edgar", "acquisition", "Johnson & Johnson 收购 by the Company", "acquired by the Company"),
        ("ev_sec_spr", "sec_edgar", "acquisition", "Medtronic 收购 SPR Therapeutics", "acquired all outstanding equity"),
        ("ev_sec_firefly", "sec_edgar", "acquisition", "Johnson & Johnson 完成收购 Firefly Bio", "completed acquisition of Firefly Bio, Inc."),
        ("ev_sec_license", "sec_edgar", "licensing", "Acme licenses antibody programme", "biopharmaceutical company"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", rows)
    for offset, (subject, *_rest) in enumerate(rows):
        con.execute(
            "INSERT INTO research_report(report_id, task_id, kind, subject, title, generated_at,"
            " sections, facts_count, gaps_count, evidence_count) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (f"event:{subject}:old", None, "event", subject, subject,
             f"2026-12-0{offset + 1}T00:00:00+00:00", "[]", 0, 0, 0))
    con.commit()
    con.close()
    called = []

    def fake_event_research(radar_db, reference_db, subject, *, title=""):
        called.append(subject)
        return research.ResearchRecord(subject=subject, title=title, sections=[])

    monkeypatch.setattr(research, "event_research", fake_event_research)
    full = research.refresh_reports(db, "unused.db", limit=25, oldest_first=True)
    assert full["failed"] == 0
    assert sorted(called) == ["ev_sec_firefly", "ev_sec_license", "ev_sec_spr"]
    for subject in ("ev_sec_ambrx", "ev_sec_malformed"):
        out = research.refresh_reports(db, "unused.db", limit=25, subject=subject)
        assert out["candidates"] == 0 and out["regenerated"] == 0
