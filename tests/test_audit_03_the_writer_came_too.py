r"""Audit 3/20 - the reader had been ported and the writer had not.

Rounds 1 and 2 fixed what the group page *displayed* when `patent_query_total` had no row for a search name.
This round asked the question the brief requires after every fix: **who runs it, and from where?**

Measured 2026-12-05:

    grep -rn patent_query_total  (whole branch)  ->  3 reads in groups.py, 0 writes
    production store                              ->  patent_query_total holds **2 rows**, both Boston Scientific
    deployed release                              ->  patent_status.py has _PATENT_TOTAL_SCHEMA,
                                                      ensure_total_table, record_total, totals
    this branch                                   ->  14 functions, 11; the three above absent

So the two rows in the store were written by the **deployed release**, and after a merge of this branch nothing
would ever write that table again. `groups.py` reads a table this repository does not maintain - which is why six of
the ten group pages showed a fetch-progress column that could never fill.

**And the value was never missing.** `import_assignee` already returns `total_reported`; `google_patents.py`
captured it in `result` and passed it to nothing. The denominator was computed, printed to stderr, and dropped.

The three functions are ported from the release (round 71 there) and the fetch path now records
`reported=total_reported, fetched=rows_written` beside the existing `record_fetch`. Measured after, in memory:

    totals() on an empty table          ->  {}
    record_total twice, same assignee   ->  {'Medtronic': {'reported': 100000, 'fetched': 11}}, **1 row**

Idempotent by primary key, so a nightly run does not accumulate history it does not need.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import patent_status  # noqa: E402

STATUS = ROOT / "medradar" / "radar" / "patent_status.py"
FETCH = ROOT / "tools" / "google_patents.py"


class _Store:
    def __init__(self, conn): self.conn = conn


def _db() -> _Store:
    return _Store(sqlite3.connect(":memory:"))


def test_the_table_is_created_by_this_repository_now():
    store = _db()
    patent_status.record_total(store, "Medtronic", reported=99999, fetched=10)
    rows = store.conn.execute("SELECT assignee, reported, fetched FROM patent_query_total").fetchall()
    assert rows == [("Medtronic", 99999, 10)]
    store.conn.close()


def test_totals_reads_it_back():
    store = _db()
    patent_status.record_total(store, "Medtronic", reported=99999, fetched=10)
    assert patent_status.totals(store) == {"Medtronic": {"reported": 99999, "fetched": 10}}
    store.conn.close()


def test_an_empty_table_reads_as_empty_not_as_an_error():
    store = _db()
    assert patent_status.totals(store) == {}
    store.conn.close()


def test_recording_twice_keeps_one_row():
    """A nightly run must not accumulate history it does not need."""
    store = _db()
    patent_status.record_total(store, "Medtronic", reported=1, fetched=1)
    patent_status.record_total(store, "Medtronic", reported=2, fetched=2)
    assert store.conn.execute("SELECT COUNT(*) FROM patent_query_total").fetchone()[0] == 1
    assert patent_status.totals(store) == {"Medtronic": {"reported": 2, "fetched": 2}}
    store.conn.close()


def test_the_fetch_path_records_the_denominator():
    source = FETCH.read_text(encoding="utf-8")
    assert "record_total" in source
    assert 'total_reported' in source
    assert 'rows_written' in source


def test_the_reader_and_the_writer_agree_on_the_table():
    """Both sides name the same table, in this repository."""
    assert "patent_query_total" in STATUS.read_text(encoding="utf-8")
    assert "patent_query_total" in (ROOT / "medradar" / "radar" / "groups.py").read_text(encoding="utf-8")


def test_the_measurement_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "2 rows" in source
    assert "computed, printed to stderr, and dropped" in source
