"""R87: the snippet cap no longer governs extraction - `body` carries the full section.

R86 measured the cost precisely: on P010033 the full body yields 21 spec values and the 1,200-character truncation
yields **0**; P030053, 90 → 0. The fix is one column, and the point of the tests below is that it is **an added column,
not a semantic change**: `snippet` still holds 1,200 characters for human review, and `body` holds the full text.

An old database (one that predates the column) must migrate in place rather than lose its rows.
"""
from __future__ import annotations

import sqlite3

from medradar.radar.fda_documents import SNIPPET_LIMIT, connect, store_document, store_sections


def _document(connection) -> int:
    document = store_document.__globals__["Document"](
        product_id="P010033", submission_kind="pma_ssed", source_url="https://example.test/x.pdf",
        sha256="0" * 40, bytes=1, pages=None, text_chars=10, text_state="extracted",
        title="P010033", fetched_at="2026-12-11T00:00:00Z", licence_note=None)
    return store_document(connection, document)


def test_the_body_column_keeps_the_whole_section(tmp_path):
    connection = connect(tmp_path / "r.db")
    try:
        document_id = _document(connection)
        long_body = "x" * (SNIPPET_LIMIT * 3) + " The catheter is 6 Fr."
        store_sections(connection, document_id, [{
            "section_name": "device_description", "heading_text": "Device Description",
            "char_start": 0, "char_end": len(long_body), "body": long_body}])
        snippet, body = connection.execute(
            "SELECT snippet, body FROM fda_document_section WHERE document_id=?", (document_id,)).fetchone()
        assert len(snippet) == SNIPPET_LIMIT, len(snippet)
        assert body == long_body, "the full body must survive"
        assert "6 Fr" in body and "6 Fr" not in snippet, "the value sits beyond the cap"
    finally:
        connection.close()


def test_an_old_database_gains_the_column_without_losing_rows(tmp_path):
    path = tmp_path / "old.db"
    legacy = sqlite3.connect(path)
    legacy.executescript(
        "CREATE TABLE fda_document (document_id INTEGER PRIMARY KEY, product_id TEXT, submission_kind TEXT,"
        " source_url TEXT, sha256 TEXT, bytes INTEGER, pages INTEGER, text_chars INTEGER, text_state TEXT,"
        " title TEXT, fetched_at TEXT, licence_note TEXT);"
        "CREATE TABLE fda_document_section (section_id INTEGER PRIMARY KEY, document_id INTEGER,"
        " section_name TEXT, heading_text TEXT, char_start INTEGER, char_end INTEGER, snippet TEXT NOT NULL,"
        " UNIQUE (document_id, section_name, char_start));"
        "INSERT INTO fda_document_section VALUES (1, 1, 'device_description', 'Device Description', 0, 10, 'old row');")
    legacy.commit()
    legacy.close()

    connection = connect(path)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(fda_document_section)")}
        assert "body" in columns
        row = connection.execute("SELECT snippet, body FROM fda_document_section").fetchone()
        assert row[0] == "old row", "the legacy snippet must survive the migration"
        assert row[1] is None, "old rows have no body; readers must fall back to snippet"
    finally:
        connection.close()
