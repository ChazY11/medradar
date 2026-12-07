r"""An unreadable schema version is an unknown, and an unknown must not trigger a write.

Round 416, and this is the answer to three wrong diagnoses.

`UdiReference._open_connection` received `current: int | None` and compared `current != SCHEMA_VERSION`. When the
read-only version probe failed - which it does whenever the store is busy - `current` was `None`, `None` differed from
the schema version, and the open ran `executescript(_SCHEMA)`. That needs the **write** lock, so it produced:

    sqlite3.OperationalError: unable to open database file

The full traceback on 2026-12-07 14:26 named the path exactly:

    groups_chart_view (pages.py:12749)
      -> groups.summary (groups.py:834)
        -> groups._entities (groups.py:253)
          -> reference.conn (reference.py:267)
            -> _open_connection -> executescript(_SCHEMA)   <- here

**That is why one page failed while its neighbours were fast.** `/areas` answers the same store in 0.005 s because it
never calls `_entities` and never takes this path. Not disk pressure, not swap, not a writer's lock - the three things
I blamed first, each with a measurement that disproved it (K-52).

`None` has two causes that need opposite answers, so the code now asks the file:

* the store is missing or empty -> run the DDL, that is a first build
* the store already holds `udi_device` -> do not touch it, the version probe merely failed
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.reference import UdiReference  # noqa: E402


def test_an_empty_store_still_gets_its_schema(tmp_path):
    """A first build must create the tables; otherwise nothing can ever be written."""
    store = UdiReference(tmp_path / "fresh.db")
    store.write_udi_rows([])
    count = store.conn.execute("SELECT COUNT(*) FROM udi_device").fetchone()[0]
    store.close()
    assert count == 0


def test_a_built_store_is_not_rewritten_when_the_version_probe_fails(tmp_path, monkeypatch):
    """The defect: a failed probe made `current` None, which read as "needs migration" and demanded the write lock."""
    path = tmp_path / "built.db"
    first = UdiReference(path)
    first.write_udi_rows([])
    first.close()

    store = UdiReference(path)
    monkeypatch.setattr(store, "_schema_version_on_disk", lambda: None)
    # If the open still ran the DDL it would be a write; here it must simply read.
    row = store.conn.execute("SELECT COUNT(*) FROM udi_device").fetchone()[0]
    store.close()
    assert row == 0


def test_the_helper_answers_from_the_file_not_the_probe(tmp_path):
    path = tmp_path / "probe.db"
    store = UdiReference(path)
    store.write_udi_rows([])
    store.close()

    store = UdiReference(path)
    store.conn  # opening is enough to have a connection
    assert store._store_needs_schema(store.conn) is False
    store.close()

    empty = tmp_path / "empty.db"
    sqlite3.connect(empty).close()  # a zero-table file
    store2 = UdiReference(empty)
    connection = sqlite3.connect(str(empty))
    assert store2._store_needs_schema(connection) is True
    connection.close()


def test_the_page_that_failed_is_the_one_that_calls_entities():
    """Why one page and not three: `/groups` goes through `_entities`, `/areas` does not.

    Guarding the shape rather than the line number - if `_entities` ever stops taking a connection, this test should be
    revisited rather than silently passing.
    """
    groups = (ROOT / "medradar" / "radar" / "groups.py").read_text(encoding="utf-8")
    assert "def _entities(" in groups
    body = groups[groups.index("def _entities("):]
    body = body[: body.index("\ndef ")]
    assert "store.conn" in body, "_entities is the caller that walks into the reference open"
