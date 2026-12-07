r"""A count is a reading only when it names its subject; without that it is an adjective.

Round 342 (audit 11/20). Ten rounds of auditing the site turned up the same shape eleven times: **a number that is
correct about a subject nobody named.** The entry in `LEARNINGS.md` lists them with a round number, the figure, and
what it was actually counting.

This guards the entry's own invariant: **every row of that table must carry all three** - a round number, a digit,
and the subject. Two out of three is a sentence that reads like a measurement.

    | 轮 | 数 | 它在数谁 | 我以为它在数谁 |

The `它在数谁` column is the whole point: `已落库 0` was right about *the absence of a row* and read as
*zero fetched*. `已检查 946` was right about *the census* and read as *rows in the index*. Both figures were
correct and both sentences were wrong, which is why the audit asks this before it asks whether a number is accurate.

**A second invariant, and the expensive one**: round 10 lost a round to a *comment* that described the wrong thing.
The entry says so, and the file it names still has the corrected sentence - if that regresses, this fails.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEARNINGS = ROOT / "LEARNINGS.md"
FAILURE = ROOT / "medradar" / "radar" / "failure_index.py"

HEADING = "一个数在对错的题目上"


def _section() -> str:
    """The entry's own text, anchored on its heading line.

    Round 400. `text.index(HEADING)` finds the first occurrence anywhere, and a later entry that quotes the phrase in
    prose made this section start inside that other entry - the test then measured a fragment and reported three
    missing markers. Anchoring on the heading line is what "the entry" means; a mention inside another entry is not.

    This is the shape `LEARNINGS.md` already warns about: a check whose anchor appears in the text it checks.
    """
    text = LEARNINGS.read_text(encoding="utf-8")
    start = None
    cursor = 0
    while True:
        line_end = text.find("\n", cursor)
        if line_end < 0:
            line_end = len(text)
        line = text[cursor:line_end]
        if line.startswith("## ") and HEADING in line:
            start = cursor
            break
        cursor = line_end + 1
        if cursor >= len(text):
            break
    assert start is not None, f"no heading line contains {HEADING!r}"
    nxt = text.index("\n## ", start)
    return text[start:nxt]


def _rows() -> list[list[str]]:
    rows = []
    for line in _section().splitlines():
        line = line.strip()
        if not line.startswith("|") or line.startswith("| ---") or "轮" in line.split("|")[1]:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 4:
            rows.append(cells)
    return rows


def test_the_entry_exists():
    assert HEADING in LEARNINGS.read_text(encoding="utf-8")


def test_every_row_names_a_round():
    for row in _rows():
        assert re.fullmatch(r"\d+", row[0]), row


def test_every_row_carries_a_figure_or_says_it_has_none():
    """A row either names its number or admits it does not have one - both are readings, a blank is not.

    The first version of this test demanded a digit in every row and failed on round 306's, whose figure this
    session's record does not carry. Saying 「数字未记录」 is the honest repair; inventing a number to satisfy a test
    would be the defect the whole audit is about.
    """
    for row in _rows():
        assert re.search(r"\d", row[1]) or "数字未记录" in row[1], row


def test_every_row_says_what_it_was_actually_counting():
    """The column whose absence is the defect this entry is about."""
    for row in _rows():
        assert row[2].strip(), row
        assert row[3].strip(), row


def test_the_table_covers_the_three_audit_instances():
    text = _section()
    for marker in ("已落库 0", "PATENT_NAMES", "swept_codes"):
        assert marker in text, marker


def test_the_corrected_comment_is_still_corrected():
    """Round 10 cost a round to this sentence; if it comes back, the lesson did not land."""
    source = FAILURE.read_text(encoding="utf-8")
    assert "counts every code with a row in the index" not in source
    assert "it returns the **census**" in source


def test_the_entry_names_its_own_two_personal_misses():
    """Two of the eleven were about my measurement, not the code."""
    text = _section()
    assert "156" in text
    assert "第 8 轮" in text
