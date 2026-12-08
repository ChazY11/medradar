r"""The same four sentences, printed twice for the same company.

Round 470. Measured 2026-12-08 on the live `/daily`: **33 rows, 12 archive blocks**, and two companies - DUNS
021717889 and 015299627 - each carried theirs in full **twice**:

    档案读数出现次数: 12
    「召回库里以该企业为」出现次数: 8
    DUNS 021717889  2 次
    DUNS 015299627  2 次

One block runs about 200 visible characters, so the page repeated roughly **400 characters of identical text** to a
reader who has ten minutes. Row lengths measured alongside: median 312 visible characters (13 phone lines), longest
689 (29 lines, more than one screen).

The second occurrence keeps the fact and drops the repetition, the way the hollow rows and the important count
already work: it points at the row that carries the reading. Nothing is lost - the first row on the page still has the
whole thing, and the pointer names the DUNS so a reader can tell it is the same company and not a coincidence.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(index: int = 1, duns: str = "021717889"):
    return {"event_id": "e%d" % index, "kind": "merger", "importance": 4,
            "title": "title %d" % index, "summary": "", "entity_name": "BSX", "entity_duns": duns,
            "entity_context": {"devices": 11596, "codes": 108, "name": "BSX", "trials": 540, "recalls": 1466}}


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_the_second_row_for_a_company_points_at_the_first():
    shown: set[str] = set()
    first = _text(daily._item(_item(1), "2026-12-08", None, shown))
    second = _text(daily._item(_item(2), "2026-12-08", None, shown))
    assert "档案读数" in first
    assert "档案读数" not in second
    assert "关联档案同上" in second
    assert "021717889" in second


def test_a_different_company_still_gets_its_reading():
    shown: set[str] = set()
    _text(daily._item(_item(1, "021717889"), "2026-12-08", None, shown))
    other = _text(daily._item(_item(2, "999999999"), "2026-12-08", None, shown))
    assert "档案读数" in other


def test_without_the_set_every_row_is_complete():
    """The front page passes its own set; a caller that passes none keeps the old behaviour."""
    assert "档案读数" in _text(daily._item(_item(1), "2026-12-08"))
    assert "档案读数" in _text(daily._item(_item(1), "2026-12-08"))


def test_the_pointed_at_row_is_named_by_duns():
    """「同上」 alone would not tell a reader it is the same legal entity rather than a similar name."""
    shown: set[str] = set()
    _text(daily._item(_item(1), "2026-12-08", None, shown))
    second = _text(daily._item(_item(2), "2026-12-08", None, shown))
    assert "DUNS 021717889" in second


def test_the_page_wires_the_set():
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "_shown_duns: set[str] = set()" in source
    assert "_item(i, date, _history, _shown_duns)" in source
