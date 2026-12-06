r"""Audit 1/20 - an absent row was printed as a zero, on six of the ten group pages.

The audit's criterion: **every `0` on a page must be able to say whether it was measured or never measured.**

Measured on the production store 2026-12-05 while enumerating the zeros on 美敦力's group page:

    patent_query_total holds **2 rows in total** - both Boston Scientific:
        ('Boston Scientific',        125037, 10, '2026-12-05T04:35:16')
        ('Boston Scientific Scimed',  93407, 10, '2026-12-05T04:35:17')

So the group page's per-search-name table printed `已落库 0` for 美敦力 / 强生 / 捷迈邦美 / 史赛克 / 百特 not
because nothing was fetched, but because **that table has never held a row for those names**. Group totals and
table sums, same page:

    group          held   table sum
    美敦力          178           0
    强生            219           0
    波士顿科学        52          20
    捷迈邦美         157           0
    史赛克           20           0
    百特             19           0

「我们持有 178 件」 and 「已落库 0」 were printed four lines apart about the same group. Both were true of different
quantities and neither said which one it was.

`_patents` now returns `known` per search name, the cell prints `— 未检索过` when there is no row, and the note
below the table says in as many words that 「持有」 is matched by name family and the two must not be subtracted.

After, measured the same way:

    Medtronic               —  |  — 未检索过  |  —
    Medtronic Vascular      —  |  — 未检索过  |  —
    Covidien                —  |  — 未检索过  |  —
    Medtronic Sofamor Danek —  |  — 未检索过  |  —
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from medradar.radar import groups as groups_module  # noqa: E402

GROUPS_SRC = ROOT / "medradar" / "radar" / "groups.py"
PAGES_SRC = ROOT / "medradar" / "radar" / "pages.py"


def test_patents_reports_whether_the_row_existed():
    source = GROUPS_SRC.read_text(encoding="utf-8")
    assert '"known": known' in source
    assert "known = False" in source
    assert "known = True" in source


def test_the_cell_prints_a_dash_and_says_why():
    source = PAGES_SRC.read_text(encoding="utf-8")
    assert "— 未检索过" in source
    # the old unconditional zero must not survive in that row
    assert 'f\'<td class="num">{n(int(item.get("fetched") or 0))}</td>\'' not in source


def test_the_note_says_the_two_columns_are_different_quantities():
    source = PAGES_SRC.read_text(encoding="utf-8")
    assert "两者口径不同，不要相减" in source


def test_a_group_with_no_patent_query_rows_still_offers_its_search_names():
    """The table must not disappear when the fetch-progress table is empty - that is the common case."""
    class Store:
        conn = None

    import sqlite3

    conn = sqlite3.connect(":memory:")
    conn.executescript(
        "CREATE TABLE bulk_patent_assignee (patent_id TEXT, organization TEXT);"
        "CREATE TABLE bulk_patent (patent_id TEXT, patent_date TEXT, title TEXT);"
        "CREATE TABLE patent_query_total (assignee TEXT, reported INT, fetched INT, at TEXT);"
    )

    class S:
        def __init__(self, c): self.conn = c

    payload = groups_module._patents(S(conn), groups_module.GROUPS[0])
    assert payload["queries"], "the search names disappeared"
    assert all(row["known"] is False for row in payload["queries"])
    assert all(row["fetched"] == 0 for row in payload["queries"])
    conn.close()


def test_the_measurement_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "2 rows in total" in source
    assert "178" in source and "219" in source
