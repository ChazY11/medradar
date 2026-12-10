"""The indication filter on `/trials`, in both states of the database.

`condition` is an optional column: production has it (7,879 of 12,294 rows since rounds 679-680), and a test
fixture may not. Round 682 learned that the hard way — the filter shipped, `/trials` returned 500 with
`NameError: name 'condition' is not defined`, and the local suite stayed green because the existing fixtures call
`trials_page(20)` without the parameter, so the new branch never ran.

These two tests are the ones that would have caught it, and they pin the pair of behaviours a reader depends on:

* with the column: `?condition=` narrows the list, the cell is shown, and the page says the match is literal;
* without it: the page still renders, the lane is absent, and **it does not claim the trials have no indication**
  — that would be a statement about the studies when the truth is a statement about our copy of the table.
"""

from __future__ import annotations

import re
import sqlite3

import pytest

from medradar.radar import pages as pages_module


_SCHEMA = """
CREATE TABLE trial (query_key TEXT, nct_id TEXT, lead_sponsor TEXT, title TEXT, status TEXT, phase TEXT,
  study_type TEXT, start_date TEXT, completion_date TEXT, enrollment TEXT, interventions TEXT, countries TEXT{extra});
"""

_ROWS = [
    ("ACME", "NCT01", "Acme", "A bradycardia study", "RECRUITING", "NA", "I", "2026-03-01", "", "100",
     "Device A", "US", "Bradycardia"),
    ("ACME", "NCT02", "Acme", "A heart failure study", "RECRUITING", "NA", "I", "2026-02-01", "", "80",
     "Device B", "US", "Heart Failure"),
    ("BETA", "NCT03", "Beta", "A mixed study", "ACTIVE_NOT_RECRUITING", "NA", "I", "2026-01-01", "", "60",
     "Device C", "DE", "Sudden Cardiac Death; Bradycardia"),
]


def _store(tmp_path, monkeypatch, *, with_condition: bool) -> None:
    db = tmp_path / ("ref-cond.db" if with_condition else "ref-nocond.db")
    con = sqlite3.connect(db)
    con.executescript(_SCHEMA.format(extra=", condition TEXT" if with_condition else ""))
    if with_condition:
        con.executemany("INSERT INTO trial VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", _ROWS)
    else:
        con.executemany("INSERT INTO trial VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        [row[:-1] for row in _ROWS])
    con.commit()
    con.close()
    monkeypatch.setenv("MEDRADAR_REFERENCE_DB", str(db))


def _text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def test_the_indication_filter_narrows_the_list_and_says_how_it_matched(tmp_path, monkeypatch):
    _store(tmp_path, monkeypatch, with_condition=True)

    everything = _text(pages_module.trials_page(50))
    narrowed = _text(pages_module.trials_page(50, "", "", "", "Bradycardia"))

    # The two rows whose cell contains the word, including the one where it is the **second** term in a list —
    # the reason the filter is a substring rather than an equality.
    assert "NCT01" in narrowed and "NCT03" in narrowed
    assert "NCT02" not in narrowed, "a row with a different indication must be filtered out"
    assert "只看适应症含「Bradycardia」的" in narrowed
    assert "筛到 2 条" in narrowed
    # The rule, printed next to the result: a keyword match is not a medical classification.
    assert "按文字包含" in narrowed and "不是医学分类" in narrowed
    # And the column itself, so the reader can see what matched.
    assert "Bradycardia" in narrowed
    assert "适应症" in narrowed
    # Unfiltered, all three appear.
    assert "NCT01" in everything and "NCT02" in everything and "NCT03" in everything


def test_without_the_column_the_page_renders_and_does_not_claim_the_trials_have_no_indication(
        tmp_path, monkeypatch):
    _store(tmp_path, monkeypatch, with_condition=False)

    plain = _text(pages_module.trials_page(50))
    asked = _text(pages_module.trials_page(50, "", "", "", "Bradycardia"))

    # The page still works: this is a store without the column, not a broken page.
    assert "NCT01" in plain and "NCT02" in plain and "NCT03" in plain
    # The lane is absent rather than empty — no 适应症 header, no claim about the studies.
    assert "适应症" not in plain, "without the column the page must not print an indication column"
    # A filter that cannot be honoured must not silently return everything **while looking filtered**. The
    # condition line is only emitted when the column exists, so asking for one here leaves the page unchanged
    # rather than showing an unfiltered list under a 「只看适应症」 heading.
    assert "只看适应症" not in asked
    assert "NCT01" in asked and "NCT02" in asked and "NCT03" in asked
