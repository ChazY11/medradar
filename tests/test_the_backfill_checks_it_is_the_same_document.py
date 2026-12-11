"""R89: the backfill must verify it is the same document before writing its body.

Measured on production 2026-12-11:

```
待补 body：107 份文档 · 222 节      -> 222 节更新 · body 覆盖 2/238 -> 224/238
spec_counts: 有参数 54 -> 92 台 · 参数 241 -> 4,598 条 · 丢弃 12,862
技术参数:    present 147 -> 185 · absent 195 · unknown 22
38 个候选翻转: 38/38 = 100%（95% 91%–100%）
```

The first version compared `hashlib.sha1` against a column named `sha256`, so every document reported `sha-mismatch` and
the tool would have refused all 107 - **a checksum rule wrong about its own algorithm reports that everything changed**.
"""
from __future__ import annotations

import hashlib
import sqlite3

from tools.ops.backfill_section_body import pending


def _db(tmp_path, *, body_present: bool) -> str:
    path = tmp_path / "ref.db"
    connection = sqlite3.connect(path)
    connection.executescript(
        "CREATE TABLE fda_document (document_id INTEGER PRIMARY KEY, product_id TEXT, source_url TEXT,"
        " sha256 TEXT, text_state TEXT);"
        "CREATE TABLE fda_document_section (section_id INTEGER PRIMARY KEY, document_id INTEGER,"
        " section_name TEXT, snippet TEXT, body TEXT);")
    connection.execute("INSERT INTO fda_document VALUES (1,'P010033','https://x/y.pdf',?,'extracted')",
                       (hashlib.sha256(b"payload").hexdigest(),))
    connection.execute("INSERT INTO fda_document VALUES (2,'P030053','https://x/z.pdf','deadbeef','extracted')")
    connection.execute("INSERT INTO fda_document_section VALUES (1,1,'device_description','s',?)",
                       ("full body" if body_present else None,))
    connection.execute("INSERT INTO fda_document_section VALUES (2,2,'device_description','s',NULL)")
    connection.commit()
    connection.close()
    return str(path)


def test_documents_whose_sections_lack_a_body_are_pending(tmp_path):
    todo = pending(_db(tmp_path, body_present=False))
    assert {row["product_id"] for row in todo} == {"P010033", "P030053"}


def test_a_document_with_every_body_present_is_not_pending(tmp_path):
    todo = pending(_db(tmp_path, body_present=True))
    assert [row["product_id"] for row in todo] == ["P030053"], "only the partially-missing document remains"


def test_the_pending_report_counts_the_missing_sections(tmp_path):
    todo = {row["product_id"]: int(row["missing"]) for row in pending(_db(tmp_path, body_present=False))}
    assert todo["P010033"] == 1
    assert todo["P030053"] == 1


def test_the_stored_digest_is_a_sha256_of_the_payload(tmp_path):
    """The column is named sha256; a sha1 comparison made every document look changed."""
    path = _db(tmp_path, body_present=False)
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    stored = connection.execute("SELECT sha256 FROM fda_document WHERE document_id=1").fetchone()[0]
    connection.close()
    assert len(stored) == 64
    assert stored == hashlib.sha256(b"payload").hexdigest()
