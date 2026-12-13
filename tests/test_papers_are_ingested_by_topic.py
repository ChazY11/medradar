"""The corpus, not the query, was the reason an engineering term found nothing.

Round 332 measured it: 5,943 indexed papers, and a title filter for ultrasonic / stapler / vessel-seal
matched **7**. The corpus is general medicine (remote monitoring, reference intervals), so `burst pressure`
had zero hits on the papers lane no matter how the lane queried.

This tool goes the other way: search Europe PMC **by topic**, store what comes back (title + abstract).
These tests pin the properties that make it safe to run against production: idempotent writes, the
importer's table not overwritten, and a dry run that touches nothing.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sqlite3

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "ingest_papers_by_query", ROOT / "tools" / "ops" / "ingest_papers_by_query.py")
assert SPEC and SPEC.loader
ingest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ingest)

ROWS = [
    {"paper_id": "PMC1", "title": "Acoustic and ultrasonic energy devices for dissection",
     "journal": "Surg Endosc", "published_at": "2021-03-01", "abstract": "burst pressure was 1470 mmHg"},
    {"paper_id": "PMC2", "title": "Vessel sealing in laparoscopic surgery",
     "journal": "Ann Surg", "published_at": "2020-01-01", "abstract": ""},
]


def _db(tmp_path: pathlib.Path) -> sqlite3.Connection:
    conn = sqlite3.connect(tmp_path / "reference.db")
    conn.executescript(ingest.SCHEMA)
    return conn


def test_a_search_result_is_stored_with_its_abstract(tmp_path):
    conn = _db(tmp_path)
    papers, abstracts = ingest.store(conn, ROWS)
    assert (papers, abstracts) == (2, 1), "两条论文，只有一条有摘要"
    assert conn.execute("SELECT count(*) FROM paper_meta").fetchone()[0] == 2
    assert conn.execute("SELECT abstract FROM paper_abstract WHERE paper_id='PMC1'"
                        ).fetchone()[0] == "burst pressure was 1470 mmHg"
    conn.close()


def test_running_the_same_query_twice_does_not_duplicate(tmp_path):
    conn = _db(tmp_path)
    ingest.store(conn, ROWS)
    papers, _ = ingest.store(conn, ROWS)
    assert papers == 0, "重复检索不应再插一遍"
    assert conn.execute("SELECT count(*) FROM paper_meta").fetchone()[0] == 2
    conn.close()


def test_the_importer_table_keeps_its_original_title(tmp_path):
    """`paper_meta` 是导入器的表：题材相同的论文再次检索到，不能把原条目改写。"""
    conn = _db(tmp_path)
    conn.execute("INSERT INTO paper_meta VALUES ('PMC1', '原标题', 'J', '2019-01-01')")
    conn.commit()
    ingest.store(conn, ROWS)
    assert conn.execute("SELECT title FROM paper_meta WHERE paper_id='PMC1'").fetchone()[0] == "原标题"
    conn.close()


def test_rows_without_a_pmcid_are_ignored(tmp_path):
    conn = _db(tmp_path)
    papers, _ = ingest.store(conn, [{"paper_id": "", "title": "no id", "journal": "", "published_at": "",
                                     "abstract": "x"}])
    assert papers == 0
    conn.close()


def test_the_dry_run_writes_nothing(tmp_path, monkeypatch):
    conn = _db(tmp_path)
    monkeypatch.setattr(ingest, "search", lambda query, limit, retries=2: ROWS)
    db_path = tmp_path / "reference.db"
    conn.close()
    code = ingest.main(["--db", str(db_path), "--query", "ultrasonic surgical", "--limit", "5", "--dry-run"])
    assert code == 0
    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT count(*) FROM paper_meta").fetchone()[0] == 0
    conn.close()
