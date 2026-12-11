"""R66: empty dossier sections are a corpus fact, not a writing style.

Every one of the 34 dossiers carries `情报事件` and `待答问题`, yet `专利/论文/失效与召回/前代` are almost always
`absent`. The tempting explanation - "the writer is shallow" - is wrong on this box, and the difference matters because
it decides who does the next round: a writer fix, or a data acquisition.

Measured 2026-12-11: patent corpus 991 patents over 271 organizations reaching 3 of 34 subjects; paper corpus 5,943
papers with 8 linked brands, none of them among these subjects; 15 FDA documents / 39 sections.

These tests pin the tool's arithmetic and its honesty about missing tables, not the live numbers.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.ops.research_coverage import measure


def _fixtures(tmp_path: Path) -> tuple[str, str]:
    radar = tmp_path / "radar.db"
    connection = sqlite3.connect(radar)
    connection.execute("CREATE TABLE research_report (report_id TEXT, subject TEXT, title TEXT, sections TEXT)")
    sections = json.dumps([
        {"title": "身份", "status": "present", "facts": ["x"]},
        {"title": "专利", "status": "absent", "facts": []},
        {"title": "技术参数", "status": "unknown", "facts": []},
    ], ensure_ascii=False)
    connection.execute("INSERT INTO research_report VALUES (?,?,?,?)",
                       ("r1", "P010031", "Medtronic Cardiac Rhythm Disease Management 获 PMA 批准 P010031/S1", sections))
    connection.execute("INSERT INTO research_report VALUES (?,?,?,?)",
                       ("r2", "P250024", "JenaValve Technology, Inc. 获 PMA 批准 P250024/S005：Trilogy", sections))
    connection.commit()
    connection.close()

    reference = tmp_path / "reference.db"
    connection = sqlite3.connect(reference)
    connection.execute("CREATE TABLE bulk_patent (patent_id TEXT, title TEXT)")
    connection.execute("CREATE TABLE bulk_patent_assignee (patent_id TEXT, organization_norm TEXT)")
    connection.execute("CREATE TABLE paper_meta (paper_id TEXT, title TEXT)")
    connection.execute("CREATE TABLE paper_brand_link (paper_brand TEXT)")
    connection.execute("CREATE TABLE fda_document (document_id TEXT)")
    connection.execute("CREATE TABLE fda_document_section (section_id TEXT)")
    connection.execute("INSERT INTO bulk_patent VALUES ('US1','x')")
    connection.execute("INSERT INTO bulk_patent_assignee VALUES ('US1','MEDTRONIC')")
    connection.execute("INSERT INTO paper_meta VALUES ('P1','y')")
    connection.execute("INSERT INTO paper_brand_link VALUES ('MICRA')")
    connection.execute("INSERT INTO fda_document VALUES ('D1')")
    connection.execute("INSERT INTO fda_document_section VALUES ('S1')")
    connection.commit()
    connection.close()
    return str(radar), str(reference)


def test_reach_is_counted_per_class(tmp_path: Path):
    radar, reference = _fixtures(tmp_path)
    data = measure(radar, reference)
    assert data["subjects"] == 2
    patents = data["classes"]["patents"]
    assert patents["organizations"] == 1
    assert patents["subjects_reachable"] == 1, "only the Medtronic dossier can reach the patent corpus"
    assert data["classes"]["papers"]["linked_brands"] == 1
    assert data["classes"]["fda_documents"]["corpus_rows"] == 1


def test_section_tally_follows_the_reports(tmp_path: Path):
    radar, reference = _fixtures(tmp_path)
    sections = measure(radar, reference)["sections"]
    assert sections["专利"]["absent"] == 2
    assert sections["技术参数"]["unknown"] == 2
    assert sections["身份"]["present"] == 2


def test_binding_gaps_name_the_corpus_not_the_writer(tmp_path: Path):
    radar, reference = _fixtures(tmp_path)
    text = " ".join(measure(radar, reference)["binding_gaps"])
    assert "专利库" in text and "够得着 1/2" in text
    assert "论文库" in text and "FDA 文档" in text


def test_a_missing_table_is_a_gap_not_a_zero(tmp_path: Path):
    radar, reference = _fixtures(tmp_path)
    connection = sqlite3.connect(reference)
    connection.execute("DROP TABLE bulk_patent")
    connection.commit()
    connection.close()
    data = measure(radar, reference)
    assert data["classes"]["patents"]["corpus_rows"] is None, "an unreadable corpus is 'unknown', never 0"
