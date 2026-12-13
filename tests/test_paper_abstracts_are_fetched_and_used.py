"""Paper abstracts: fetch them honestly, store them separately, and never let their absence fake a zero.

Round 331 measured the real constraint behind 「爆破压」 answering 0 on the papers lane: `paper_meta` has
title/journal/date and **no abstract column at all**. `paper_meta.paper_id` is a PMC id (2,000/2,000
sampled), and Europe PMC serves `abstractText` by `PMCID:` — verified live, 2/2 fetched with real text.

Three properties this pins:
* the tool writes to its own table (`paper_abstract`), leaving the importer's table alone;
* re-running is idempotent (already-fetched papers are skipped);
* a database without `paper_abstract` degrades the lane to title-only instead of answering 「读不出来」.
"""

from __future__ import annotations

import sqlite3
import subprocess
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "ops" / "backfill_paper_abstracts.py"
ANSWER = (ROOT / "medradar" / "radar" / "answer.py").read_text(encoding="utf-8")


def _fixture(tmp_path: pathlib.Path) -> pathlib.Path:
    db = tmp_path / "reference.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE paper_meta (paper_id TEXT PRIMARY KEY, title TEXT, journal TEXT,"
                 " published_at TEXT)")
    conn.executemany("INSERT INTO paper_meta VALUES (?,?,?,?)",
                     [("PMC1", "burst pressure in vessel sealing", "J", "2020-01-01"),
                      ("PMC2", "thermal spread of ultrasonic devices", "J", "2021-01-01")])
    conn.commit()
    conn.close()
    return db


def _run(db: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), "--db", str(db), *args],
                          capture_output=True, text=True, encoding="utf-8")


def test_a_dry_run_lists_papers_and_changes_nothing(tmp_path):
    db = _fixture(tmp_path)
    out = _run(db, "--limit", "5", "--dry-run")
    assert out.returncode == 0, out.stderr
    assert "待取 2 篇" in out.stdout
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT count(*) FROM paper_abstract").fetchone()[0] == 0
    conn.close()


def test_the_table_is_created_and_kept_apart_from_the_importer_table(tmp_path):
    db = _fixture(tmp_path)
    _run(db, "--limit", "1", "--dry-run")
    conn = sqlite3.connect(db)
    cols = [row[1] for row in conn.execute("PRAGMA table_info(paper_abstract)")]
    assert cols == ["paper_id", "abstract", "source", "fetched_at"]
    # paper_meta 的列不能被改动：下游可能按列号读它
    meta_cols = [row[1] for row in conn.execute("PRAGMA table_info(paper_meta)")]
    assert meta_cols == ["paper_id", "title", "journal", "published_at"]
    conn.close()


def test_already_fetched_papers_are_not_fetched_again(tmp_path):
    db = _fixture(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE paper_abstract (paper_id TEXT PRIMARY KEY, abstract TEXT NOT NULL,"
                 " source TEXT NOT NULL DEFAULT 'europepmc', fetched_at TEXT NOT NULL)")
    conn.execute("INSERT INTO paper_abstract VALUES ('PMC1', 'already here', 'europepmc', '2026-01-01')")
    conn.commit()
    conn.close()
    out = _run(db, "--limit", "5", "--dry-run")
    assert "待取 1 篇" in out.stdout, out.stdout


def test_the_query_field_is_pmcid_not_the_wrong_one(tmp_path):
    """字段写错会静默返回「没有摘要」，所以只检查**真正构造查询的那一行**。

    注意：源码的注释里写着错误写法（`PMC_ID:` → hitCount=0）作为说明，
    所以不能用「全文不含该字符串」来判定——那会把注释当成 bug。
    """
    code_lines = [line for line in TOOL.read_text(encoding="utf-8").splitlines()
                  if not line.lstrip().startswith("#")]
    query_lines = [line for line in code_lines if '"query"' in line]
    assert query_lines, "找不到构造 query 的那一行"
    assert all("PMCID:" in line for line in query_lines), query_lines
    assert not any("PMC_ID:" in line for line in query_lines), query_lines


def test_the_lane_searches_abstracts_and_states_coverage():
    assert ANSWER.count("a.abstract LIKE ?") == 2
    assert "摘要覆盖" in ANSWER and "SELECT COUNT(*) FROM paper_abstract" in ANSWER


def test_the_lane_degrades_to_title_only_without_the_table():
    """没有 paper_abstract 时不能答「读不出来」——那会让四线变三线。"""
    assert "`paper_abstract` 还没建时退回只查标题" in ANSWER
    assert 'quiet.note("answer@papers_abstract", error)' in ANSWER
