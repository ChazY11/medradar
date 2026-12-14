"""Round 364 — a P row whose product is no longer archived must be pruned, not left as "0 archived sections".

Production 2026-12-14 after the 510(k) rebuild: spec_counts had 141 P rows; tools/ops/spec_counts_pma.py
rewrote 135 of them (2026-12-14) and left 6 rows from 2026-12-11 — P140019, P980040, P990004, P990019,
P990040, P990075 — each with sections=0 specs=0 and no fda_document row at all. research._specs_section
reads that row and tells the reader 「从 0 段已归档段落抽到 0 条规格」, which is false for a document that
is no longer in the archive. build() now deletes P rows that are not in the current archived set.
"""

from __future__ import annotations

import pathlib
import sqlite3
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

pma = pytest.importorskip("tools.ops.spec_counts_pma")


def _reference_db(path: pathlib.Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE fda_document (document_id TEXT, product_id TEXT, submission_kind TEXT);"
        "CREATE TABLE fda_document_section (section_id TEXT, document_id TEXT, section_name TEXT,"
        " snippet TEXT, body TEXT);"
    )
    conn.execute("INSERT INTO fda_document VALUES ('d1', 'P123456', 'pma_ssed')")
    conn.execute(
        "INSERT INTO fda_document_section VALUES ('s1', 'd1', 'device_description', ?, ?)",
        ("The device is 13 cm long.", "The device is 13 cm long and has a 5 mm tip."))
    conn.commit()
    conn.close()


def _radar_db(path: pathlib.Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE spec_counts (identifier TEXT PRIMARY KEY, sections INTEGER NOT NULL,"
        " specs INTEGER NOT NULL, rejected INTEGER NOT NULL, computed_at TEXT NOT NULL,"
        " file_mtime REAL NOT NULL DEFAULT 0);"
    )
    conn.execute("INSERT INTO spec_counts VALUES ('P987654', 0, 0, 0, '2026-12-11T18:27:54Z', 0)")
    conn.execute("INSERT INTO spec_counts VALUES ('P123456', 0, 0, 0, '2026-12-11T18:27:54Z', 0)")
    conn.commit()
    conn.close()


def test_a_p_row_that_is_no_longer_archived_is_pruned(tmp_path):
    ref = tmp_path / "reference.db"
    radar = tmp_path / "radar.db"
    _reference_db(ref)
    _radar_db(radar)

    stats = pma.build(str(ref), str(radar))

    conn = sqlite3.connect(radar)
    rows = conn.execute("SELECT identifier, specs FROM spec_counts ORDER BY identifier").fetchall()
    conn.close()
    assert [r[0] for r in rows] == ["P123456"], "不再归档的 P 行要删掉"
    assert rows[0][1] >= 1, "归档的这份要按当前提取器重算"
    assert stats.get("pruned") == 1
