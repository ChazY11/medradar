r"""A connection opened per request cannot be opened while a writer holds the file.

Round 473, closing K-59. Measured 2026-12-08 on the public site:

    /trials                            500 | 0.555 s      five times out of five
    /areas /sources /voices /           200 | 0.05 s       same store, same process

and the exclusions, each measured: schema version 3 = 3, file `medradar:medradar 644`, `/` 11 GB free, no `.db` descriptor
held by the web process, `udi_device` present in `sqlite_master`, and a direct `UdiReference(...)` opening and counting
7,356 trials from a shell.

The difference is in `_reference_store()`: four call sites opened a **fresh** `UdiReference` on every request, while 68
others use the store the service opened at startup. `reference.py`'s own comment records the mechanism from round 45:

    the store was written while the service held it open, and from 20:59:40 every page that needed a **new** connection
    failed with `sqlite3.OperationalError: unable to open database file` … A restart cleared it

Measured this round: `medradar-intel-pipeline.service` had been writing for **31 minutes** and the retry trail beside that
comment held **42,430** entries, its counter past 226. So the reader-facing failure was: the writer runs, the pages that
open the file die, and the pages that already hold it are fine.

The store is now opened once and reused, which is what every healthy neighbour was already doing.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PAGES = ROOT / "medradar" / "radar" / "pages.py"


def _body() -> str:
    source = PAGES.read_text(encoding="utf-8")
    start = source.index("def _reference_store():")
    return source[start:start + 4000]


def test_the_store_is_memoised():
    """The measured defect: a fresh connection per request."""
    assert "_REFERENCE_STORE" in PAGES.read_text(encoding="utf-8")
    body = _body()
    assert "if _REFERENCE_STORE is not None" in body
    assert "_REFERENCE_STORE = UdiReference(" in body


def test_it_answers_the_same_object_twice():
    """Without this the cache is a comment."""
    import tempfile

    from medradar.radar import pages

    pages._REFERENCE_STORE = None
    with tempfile.TemporaryDirectory() as raw:
        path = Path(raw) / "empty.db"
        path.write_bytes(b"")
        import os

        old = os.environ.get("MEDRADAR_REFERENCE_DB")
        os.environ["MEDRADAR_REFERENCE_DB"] = str(path)
        try:
            first = pages._reference_store()
            second = pages._reference_store()
            assert first is not None
            assert first is second, "a second call must not open a second connection"
        finally:
            pages._REFERENCE_STORE = None
            if old is None:
                os.environ.pop("MEDRADAR_REFERENCE_DB", None)
            else:
                os.environ["MEDRADAR_REFERENCE_DB"] = old


def test_a_missing_file_still_answers_none():
    """The state the pages handle with `is None`; it must not become an exception."""
    import os
    import tempfile

    from medradar.radar import pages

    pages._REFERENCE_STORE = None
    with tempfile.TemporaryDirectory() as raw:
        old = os.environ.get("MEDRADAR_REFERENCE_DB")
        os.environ["MEDRADAR_REFERENCE_DB"] = str(Path(raw) / "absent.db")
        try:
            assert pages._reference_store() is None
        finally:
            if old is None:
                os.environ.pop("MEDRADAR_REFERENCE_DB", None)
            else:
                os.environ["MEDRADAR_REFERENCE_DB"] = old


def test_the_reason_is_written_down_where_the_connection_is_opened():
    body = _body()
    assert "Round 473" in body
    assert "42,430" in body


def test_the_request_scoped_store_is_memoised_too():
    """Round 474. The same defect one layer down: /proc/<pid>/fd held 9 descriptors, then 8 after ten requests."""
    source = PAGES.read_text(encoding="utf-8")
    assert "_SERVICE_STORE" in source
    body = source[source.index("    def _store():"):]
    body = body[:body.index("\n    def ")]
    assert "_SERVICE_STORE is not None" in body
    assert body.count("UdiReference(str(path))") == 1


def test_a_cached_connection_is_not_thread_bound():
    """Round 477b. Round 474 cached the store and `/company` went 200 -> 500 within minutes:

        sqlite3.ProgrammingError: SQLite objects created in a thread can only be used in that same thread.

    The default `check_same_thread=True` exists to catch exactly that. It is lifted for this store because every use is
    a read; the alternative puts the per-request open back.
    """
    source = (ROOT / "medradar" / "radar" / "reference.py").read_text(encoding="utf-8")
    assert source.count("check_same_thread=False") >= 2, "both the store and its version probe"
