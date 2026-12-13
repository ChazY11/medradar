"""Ingest was silently dropping whole topics: `resultType=core` can answer 200 with an empty body.

Measured on the production server (2026-12-13), one query, two result types:

    resultType=core   http=200  19.4 s  size=0      → hitCount None, 0 records
    resultType=lite   http=200  28.8 s  size=17679  → hitCount 2608, 100 records

The tool used `core`, got `[]`, printed 「命中 0」 and moved on — so 「vessel sealing」(2,608 papers) and
「surgical stapler」(18,905) were both dropped in round 333. That is the third success-looking zero in this
track, so the tool now separates three states: **ok**, **failed (with the reason)**, and **ok but nothing
matched**. Only the third is allowed to read as zero.

`. . .` The properties pinned here are the three states and the two-phase fetch.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sqlite3

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "ingest_papers_by_query", ROOT / "tools" / "ops" / "ingest_papers_by_query.py")
assert SPEC and SPEC.loader
ingest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ingest)

ROWS = [
    {"paper_id": "PMC1", "title": "Acoustic and ultrasonic energy devices",
     "journal": "Surg Endosc", "published_at": "2021-03-01", "abstract": ""},
    {"paper_id": "PMC2", "title": "Vessel sealing in laparoscopic surgery",
     "journal": "Ann Surg", "published_at": "2020-01-01", "abstract": ""},
]


class _FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def _db(tmp_path: pathlib.Path) -> sqlite3.Connection:
    conn = sqlite3.connect(tmp_path / "reference.db")
    conn.executescript(ingest.SCHEMA)
    return conn


def test_an_empty_body_is_reported_as_a_failure_not_as_zero_results(monkeypatch):
    """实测：`resultType=core` 对 "vessel sealing" 返回 200 + 0 字节。这不能算「没有结果」。"""
    monkeypatch.setattr(ingest.urllib.request, "urlopen", lambda *a, **k: _FakeResponse(b""))
    monkeypatch.setattr(ingest.time, "sleep", lambda *_: None)
    rows, status = ingest.search("vessel sealing", 20, retries=0)
    assert rows == []
    assert status != "ok" and "empty response body" in status


def test_a_real_answer_returns_records_and_ok(monkeypatch):
    payload = {"hitCount": 2, "resultList": {"result": [
        {"pmcid": "PMC1", "title": "Acoustic and ultrasonic energy devices",
         "journalTitle": "Surg Endosc", "firstPublicationDate": "2021-03-01"},
        {"pmcid": "PMC2", "title": "Vessel sealing"},
    ]}}
    monkeypatch.setattr(ingest.urllib.request, "urlopen",
                        lambda *a, **k: _FakeResponse(json.dumps(payload).encode()))
    rows, status = ingest.search("vessel sealing", 20)
    assert status == "ok"
    assert [row["paper_id"] for row in rows] == ["PMC1", "PMC2"]
    assert rows[0]["abstract"] == "", "摘要由第二阶段取，清单阶段不编造"


def test_hitcount_above_zero_with_no_parsable_records_is_a_failure(monkeypatch):
    """接口说「有 2,608 条」但一条也解析不出来——这是故障，不是空。"""
    payload = {"hitCount": 2608, "resultList": {"result": [{"title": "没有 pmcid"}]}}
    monkeypatch.setattr(ingest.urllib.request, "urlopen",
                        lambda *a, **k: _FakeResponse(json.dumps(payload).encode()))
    monkeypatch.setattr(ingest.time, "sleep", lambda *_: None)
    rows, status = ingest.search("vessel sealing", 20, retries=0)
    assert rows == []
    assert "no parsable records" in status


def test_abstracts_arrive_in_the_second_phase(tmp_path, monkeypatch):
    conn = _db(tmp_path)
    db_path = tmp_path / "reference.db"
    conn.close()
    monkeypatch.setattr(ingest, "search", lambda q, n, retries=2: (list(ROWS), "ok"))
    monkeypatch.setattr(ingest, "fetch_batch_verified",
                        lambda ids, retries=2: {"PMC1": "burst pressure 1470 mmHg"})
    code = ingest.main(["--db", str(db_path), "--query", "vessel sealing", "--limit", "5"])
    assert code == 0
    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT count(*) FROM paper_meta").fetchone()[0] == 2
    stored = dict(conn.execute("SELECT paper_id, abstract FROM paper_abstract"))
    assert stored == {"PMC1": "burst pressure 1470 mmHg"}, "只写取到的摘要，不补齐不编造"
    conn.close()


def test_writes_are_idempotent_and_keep_the_importer_title(tmp_path):
    conn = _db(tmp_path)
    conn.execute("INSERT INTO paper_meta VALUES ('PMC1', '原标题', 'J', '2019-01-01')")
    conn.commit()
    first, _ = ingest.store(conn, ROWS)
    second, _ = ingest.store(conn, ROWS)
    assert first == 1, "第一次只新增 PMC2（PMC1 已存在）"
    assert second == 0, "同一批再写一次不应新增任何论文"
    assert conn.execute("SELECT title FROM paper_meta WHERE paper_id='PMC1'").fetchone()[0] == "原标题"
    conn.close()


def test_rows_without_a_pmcid_are_ignored(tmp_path):
    conn = _db(tmp_path)
    papers, _ = ingest.store(conn, [{"paper_id": "", "title": "no id", "journal": "",
                                     "published_at": "", "abstract": "x"}])
    assert papers == 0
    conn.close()
