"""Before moving work to the client, measure what the server actually spends.

Round 303, on the brief's fourth point: 「不要所有运算由我们的服务器承担，可以分担到客户的设备上进行一部分运算」.

Measured against the production service 2026-12-05, and the answer is not the expected one:

    page                     bytes    time
    /                       19,671   0.008s   cache hit
    /map                    52,385   0.013s   cache hit
    /previews              178,943   0.008s   cache hit
    /compare?q=…            18,318   **0.253s** live, uncached
    /compare 4 companies             **0.521s**

**The server is not slow.** Every page but one answers in 3-13 ms from cache. Moving computation off this box
would save almost nothing on nine pages out of ten.

**One page is live**: `/compare` costs about 0.15 s per uncached company - four companies is 0.52 s, the only
page on the site that gets slower with what the reader does.

**And the client currently computes nothing at all.** `/map` is 52 KB of which:

    <script>   0
    <canvas>   0
    <table>   16      all server-rendered
    <li>      93
    style="…" 65

Zero lines of JavaScript for computation. Sorting, filtering, expanding: every one is a full page round trip,
and on `/preprints` that means re-sending 179 KB.

So the offload has a real target and it is not "make the server do less SQL" - the browser has no database. It is
**presentation after the query**: sorting and filtering rows already in the HTML, and computing `/compare`'s
ranking and ratios in the browser from a JSON payload instead of the server shipping conclusions.

**What must not move**: `basis_check`, `first_party_audit`, `group_regression`. Those compare a page against the
database, and a check that runs on the same machine as the page under test can be made to agree with it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "radar" / "SERVER_VS_CLIENT.md"


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_the_document_exists_and_carries_the_measurement():
    assert DOC.is_file()
    text = _text()
    assert "0.253s" in text and "0.521s" in text


def test_it_says_the_server_is_not_slow():
    """The measurement contradicted the assumption, and the document has to lead with that."""
    text = _text()
    assert "服务端不慢" in text


def test_it_records_that_the_client_computes_nothing():
    text = _text()
    assert "客户端现在是零" in text
    assert "<script>" in text and "0" in text


def test_it_separates_what_may_move_from_what_may_not():
    """A check that runs next to the page it judges can be made to agree with that page."""
    text = _text()
    assert "不能挪的" in text
    for name in ("basis_check", "first_party_audit", "group_regression"):
        assert name in text, name


def test_the_measurement_command_is_reproducible():
    text = _text()
    assert "curl -sS -o /dev/null" in text
    assert "127.0.0.1:8791" in text


def test_every_time_it_cites_has_a_page_attached():
    """A number without its subject is not a reading - checked on the table rows, where the pairing is claimed.

    Code blocks pair a time with the company or page on the same line by position, which is a layout, not a
    claim; the table rows are where "this page, this many seconds" is asserted.
    """
    text = _text()
    rows = [line for line in text.splitlines() if line.startswith("|") and re.search(r"\d\.\d{3}s", line)]
    assert rows, "no table row carries a timing - the document stopped stating its numbers"
    for line in rows:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        assert cells[0] and cells[0] != "---", line
        assert cells[2 if len(cells) > 2 else 1], line
