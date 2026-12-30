"""Round 226: answer lane audit must read the cards the live page actually renders.

The reader-facing /answer titles are localised to 器械与公司 / 临床试验 / 论文 / 专利.
The auditor captured only ASCII [a-z]+ labels, so selfcheck reported "页面上只解析出 0 条线".
These fixtures copy the real markup and retain the legacy English shape as a compatibility test.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_localized_cards_map_to_the_four_canonical_lanes():
    from tools.answer_audit import LANE, lane_key, parse_lanes

    body = (
        '<div class="card"><h3>器械与公司 · <b>19</b> 条</h3><p>UDI</p></div>'
        '<div class="card"><h3>临床试验 · <b>416</b> 条</h3><p>ClinicalTrials.gov</p></div>'
        '<div class="card"><h3>论文 · <b>77</b> 条</h3><p>Europe PMC</p></div>'
        '<div class="card"><h3>专利 · <b>4</b> 条</h3><p>Google Patents</p></div>'
    )
    assert len(LANE.findall(body)) == 4
    assert parse_lanes(body) == {"devices": 19, "trials": 416, "papers": 77, "patents": 4}
    assert lane_key("器械与公司") == "devices" and lane_key("临床试验") == "trials"
    assert lane_key("论文") == "papers" and lane_key("专利") == "patents"


def test_legacy_english_card_titles_and_comma_numbers_still_parse():
    from tools.answer_audit import parse_lanes

    body = ('<h3>devices · <b>1,272</b> 条</h3>'
            '<h3>trials · 33 条</h3>'
            '<h3>papers · 0 条 （这条线里没有命中）</h3>'
            '<h3>patents · 1 条</h3>')
    assert parse_lanes(body) == {"devices": 1272, "trials": 33, "papers": 0, "patents": 1}


def test_localized_page_counts_can_turn_red_and_missing_lane_is_cannot_say():
    from tools.answer_audit import CannotSay, page_counts

    body = ('<h3>器械与公司 · <b>19</b> 条</h3>'
            '<h3>临床试验 · <b>416</b> 条</h3>'
            '<h3>论文 · <b>77</b> 条</h3>'
            '<h3>专利 · <b>4</b> 条</h3>')
    assert page_counts("http://unused", None, "x", html=body) == {
        "devices": 19, "trials": 416, "papers": 77, "patents": 4}
    with pytest.raises(CannotSay):
        page_counts("http://unused", None, "x", html="<h3>论文 · <b>77</b> 条</h3>")


def test_devices_total_excludes_display_only_fuzzy_model_samples():
    from types import SimpleNamespace
    import sqlite3
    from medradar.radar.answer import search

    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE udi_company (company_name TEXT, device_count INTEGER);
        CREATE TABLE udi_device (di TEXT, brand_name TEXT, company_name TEXT, version_or_model TEXT, labeler_duns TEXT);
        CREATE TABLE udi_premarket (submission_number TEXT);
    """)
    con.execute("INSERT INTO udi_company VALUES ('ZIMMER BIOMET', 1200)")
    for i in range(8):
        con.execute("INSERT INTO udi_device VALUES (?,?,?,?,?)",
                    (f"DI{i}", f"Biomet sample brand {i}", "ZIMMER BIOMET", f"M{i}", f"DUNS{i}"))
    con.commit()
    result = search(SimpleNamespace(conn=con), "Biomet")
    dev = next(lane for lane in result["lanes"] if lane["key"] == "devices")
    # One company-name hit. The eight fuzzy brand rows are display examples; old code added the
    # five LIMIT-sample rows to the total and reported six (and would change with page size).
    assert dev["total"] == 1, dev
    assert len(dev["rows"]) == 5 and any("Biomet sample brand" in str(r["title"]) for r in dev["rows"])
    assert "展示样本，不计入" in dev["note"]


def test_patent_independent_sql_uses_documented_expansion_groups(tmp_path):
    import sqlite3
    from tools.answer_audit import sql_counts

    db = tmp_path / "audit.db"
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE udi_company (company_name TEXT, device_count INTEGER);
        CREATE TABLE bulk_patent (patent_id TEXT PRIMARY KEY, title TEXT, patent_date TEXT);
        CREATE TABLE bulk_patent_assignee (patent_id TEXT, organization_norm TEXT, assignee_type TEXT);
    """)
    con.execute("INSERT INTO udi_company VALUES ('ZIMMER BIOMET', 1200)")
    patents = [
        ("US1", "Spinal implant", "ZIMMER SPINE", "applicant"),
        ("US2", "Knee system", "ZIMMER BIOMET SPINE", "applicant"),
        ("US3", "Bone screw", "BIOMET INC", "applicant"),
        ("US4", "Biomet branded title", "OTHER MANUFACTURER", "applicant"),
        ("US5", "Zimmer titled patent", "QUERY MATCHED", "query_matched"),
    ]
    for pid, title, org, kind in patents:
        con.execute("INSERT INTO bulk_patent VALUES (?,?,?)", (pid, title, "2020-01-01"))
        con.execute("INSERT INTO bulk_patent_assignee VALUES (?,?,?)", (pid, org, kind))
    con.commit()
    con.close()
    counts = sql_counts(str(db), "Biomet")
    # expand_query(Biomet) gives one corporate group Zimmer|Zimmer Biomet|Biomet. Four distinct
    # applicant/title matches survive; the query_matched artifact is excluded. Old SQL counted only
    # organization_norm LIKE %BIOMET% = 1 and falsely accused the page/code of drift.
    assert counts == {"devices": 1, "patents": 4}, counts
