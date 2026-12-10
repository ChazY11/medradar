"""Round 725: L3's first closed loop - event -> task -> evidence-backed research record.

Three claims are under test, and each one is a place this could quietly become fiction:

1. **Only addressable events become tasks.** A research record is keyed by a submission number; an event that
   names only a company has no device identity, and queuing it would produce nine sections of "查不到".
2. **The record says which of present/absent/unknown each section is.** "Not measured", "measured and empty" and
   "measured and present" are three different statements, and the L1 rules are that they never collapse.
3. **A task is only queued when something can consume it** - the queue's own rule, reused rather than re-invented.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.intelligence.events.store import EventStore
from medradar.radar import research_queue
from medradar.radar.ledger import ObservationLedger
from medradar.radar.research import (ABSENT, PRESENT, UNKNOWN, ensure_research_tables,
                                     research_subject, save_report)
from medradar.radar.research_tasks import candidates, statistics, subject_of


def _radar(tmp_path: Path) -> Path:
    handle = ObservationLedger(tmp_path / "radar.db")
    handle.ensure_source("openfda_device", label="FDA", adapter_version="a1", cadence_hours=24)
    handle.close()
    EventStore(str(tmp_path / "radar.db"))          # creates intel_event on the same database
    ensure_research_tables(tmp_path / "radar.db")
    connection = sqlite3.connect(str(tmp_path / "radar.db"))
    with connection:
        connection.execute(
            "INSERT INTO intel_event(event_id, event_type, status, title, summary, event_date,"
            " first_detected_at, importance, confidence, source_id, entities_json, evidence_json,"
            " updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("ev1", "regulatory_approval", "completed",
             "FDA clears K263827 (PHILIPS INTELLIVUE)", "", "2026-12-01",
             "2026-12-01T10:00:00+00:00", 0.9, 0.8, "openfda_510k", "[]", "[]",
             "2026-12-01T10:00:00+00:00"))
        connection.execute(
            "INSERT INTO intel_event(event_id, event_type, status, title, summary, event_date,"
            " first_detected_at, importance, confidence, source_id, entities_json, evidence_json,"
            " updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("ev2", "acquisition", "completed", "Boston Scientific 收购某公司", "",
             "2026-12-02", "2026-12-02T10:00:00+00:00", 0.95, 0.7, "sec_edgar",
             '[{"name": "Boston Scientific", "role": "acquirer", "identifier": "boston_scientific"}]',
             "[]", "2026-12-02T10:00:00+00:00"))
    connection.close()
    return tmp_path / "radar.db"


def _reference(tmp_path: Path) -> Path:
    path = tmp_path / "reference.db"
    connection = sqlite3.connect(str(path))
    connection.executescript(
        """
        CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
            trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT,
            date_received TEXT, decision_code TEXT, supplement_type TEXT, supplement_reason TEXT,
            advisory_committee TEXT, city TEXT, state TEXT, device_class TEXT, regulation_number TEXT,
            source_url TEXT);
        CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT,
            evidence TEXT, extracted_at TEXT);
        CREATE TABLE k510_lineage(subject_k TEXT, predicate_k TEXT, section_name TEXT, evidence TEXT,
            extracted_at TEXT, source TEXT);
        CREATE TABLE pdf_link_check(k_number TEXT PRIMARY KEY, url TEXT, http_status INTEGER,
            content_bytes INTEGER, content_type TEXT, checked_at TEXT, note TEXT);
        CREATE TABLE maude_failure_index(product_code TEXT, model_norm TEXT, brand_norm TEXT,
            event_type TEXT, date_received TEXT);
        CREATE TABLE paper_device_link(brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT,
            year TEXT, match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);
        CREATE TABLE bulk_patent(patent_id TEXT PRIMARY KEY, title TEXT, patent_date TEXT,
            patent_type TEXT);
        CREATE TABLE bulk_patent_assignee(patent_id TEXT, applicant_norm TEXT);
        """
    )
    with connection:
        connection.execute("INSERT INTO product_name VALUES('K263827','INTELLIVUE MX800','device_description','x','2026-12-05')")
        connection.execute("INSERT INTO pdf_link_check VALUES('K263827','https://example.test/pdf26/K263827.pdf',200,1264000,'application/pdf','2026-12-10','ok')")
        connection.execute("INSERT INTO k510_lineage VALUES('K263827','K262165','Predicate Device','claim','2026-12-10','corpus510k')")
    connection.close()
    return path


def test_an_event_that_names_a_submission_number_is_addressable(tmp_path):
    radar = _radar(tmp_path)
    stats = statistics(radar, since_days=30)
    assert stats["events"] == 2
    assert stats["with_subject"] == 1, "the acquisition names a company, not a submission"
    assert stats["addressable_rate"] == 0.5
    found = candidates(radar, limit=10, since_days=30)
    assert [item["subject"] for item in found] == ["K263827"]
    assert found[0]["priority"] == 10


def test_subject_extraction_prefers_a_resolved_identifier_over_prose():
    event = {"title": "clearance mentions K111111",
             "entities_json": '[{"name": "INTELLIVUE", "identifier": "K263827", "role": "device"}]',
             "evidence_json": "[]"}
    assert subject_of(event) == "K263827"


def test_the_queue_refuses_to_accept_work_nobody_can_consume(tmp_path):
    radar = _radar(tmp_path)
    refused = research_queue.enqueue(str(radar), kind="device_research", subject="K263827",
                                     dedupe_key="device_research|K263827|live")
    assert refused.ok is False and refused.reason.startswith("no_live_node")

    research_queue.heartbeat(str(radar), "node-1", note="test")
    accepted = research_queue.enqueue(str(radar), kind="device_research", subject="K263827",
                                      dedupe_key="device_research|K263827|live")
    assert accepted.ok is True and accepted.reason == "queued"
    again = research_queue.enqueue(str(radar), kind="device_research", subject="K263827",
                                   dedupe_key="device_research|K263827|live")
    assert again.reason == "already_queued", "the same subject is one task, not two"


def test_the_record_marks_each_section_present_absent_or_unknown(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    record = research_subject(radar, reference, "K263827")
    by_id = {section.section_id: section for section in record.sections}
    assert set(by_id) == {"identity", "regulatory_basis", "specs", "lineage", "failures",
                          "patents", "papers", "events", "open_questions"}
    assert by_id["identity"].status == PRESENT
    assert by_id["regulatory_basis"].status == PRESENT
    assert by_id["lineage"].status == PRESENT
    # No product_code in the fixture: MAUDE cannot be located, and says so rather than reporting zero incidents.
    assert by_id["failures"].status == UNKNOWN
    assert "product_code" in by_id["failures"].gap
    # No rows in paper_device_link: absent, and the reason is the known corpus boundary.
    assert by_id["papers"].status == ABSENT
    assert by_id["open_questions"].status in (PRESENT, ABSENT)
    assert record.facts_count > 0 and record.gaps_count >= 2


def test_a_full_cycle_writes_a_report_and_closes_the_task(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    research_queue.heartbeat(str(radar), "node-1")
    for item in candidates(radar, limit=5, since_days=30):
        research_queue.enqueue(str(radar), kind="device_research", subject=item["subject"],
                               dedupe_key=f"device_research|{item['subject']}|live",
                               payload={"event_id": item["event_id"]})

    claimed = research_queue.claim(str(radar), node_id="node-1")
    assert claimed.ok and claimed.task["subject"] == "K263827"
    record = research_subject(radar, reference, claimed.task["subject"])
    report_id = save_report(radar, record, task_id=claimed.task["task_id"])
    done = research_queue.report(str(radar), task_id=claimed.task["task_id"], node_id="node-1",
                                 ok=True, result={"report_id": report_id})
    assert done.ok and done.task["state"] == "DONE"

    connection = sqlite3.connect(str(radar))
    try:
        row = connection.execute("SELECT subject, facts_count, gaps_count, evidence_count, sections"
                                 " FROM research_report WHERE report_id = ?", (report_id,)).fetchone()
    finally:
        connection.close()
    assert row[0] == "K263827" and row[1] > 0 and row[4].startswith("[")
    assert research_queue.backlog(str(radar))["by_state"] == {"DONE": 1}

