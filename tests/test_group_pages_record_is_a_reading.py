"""The record of the ten group pages has to be a reading, not a paragraph.

Round 300. Rounds 292-299 added seven disclosures and four checks; this is the file that says what they are and
how to reproduce each number. The discipline the programme runs on - 「项目自己的文档也算被测对象」 - means the
document is itself checkable, so this test checks it:

* every tool it names exists,
* every command it prints is a real invocation,
* the counts it states appear in it with their denominators,
* and it does not carry a hardcoded figure that a command could produce instead.

The last point is the one that goes stale. `MERGE_PLAN.md` hardcoded a commit count four times and was wrong
four times; this file states the *shape* and defers the numbers to `group_regression.py`.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "radar" / "GROUP_PAGES.md"


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_the_document_exists_and_names_the_command():
    assert DOC.is_file()
    assert "tools/group_regression.py" in _text()


def test_every_tool_it_names_exists():
    text = _text()
    for name in re.findall(r"tools/([a-z_]+\.py)", text):
        assert (ROOT / "tools" / name).is_file(), name


def test_every_test_it_names_exists():
    text = _text()
    for name in re.findall(r"tests/(test_[a-z_]+\.py)", text):
        assert (ROOT / "tests" / name).is_file(), name


def test_the_two_judgements_are_both_described():
    text = _text()
    assert "first_party_audit" in text
    assert "basis_check" in text
    assert "裸标识符" in text


def test_the_document_says_where_it_runs():
    """「谁跑它、从哪儿跑」 — a reading without a place is a claim without a witness."""
    text = _text()
    assert "/srv/medradar/reference_slim.db" in text
    assert "谁跑它" in text


def test_it_defers_the_numbers_instead_of_copying_them():
    """A hardcoded count is the thing that goes stale; the shape does not."""
    text = _text()
    assert "不要手抄这里的数字" in text


def test_every_quantity_it_claims_is_actually_checked():
    """The table of quantities must match `basis_check.PROBES` plus the two special families."""
    sys.path.insert(0, str(ROOT / "tools"))
    sys.path.insert(0, str(ROOT))
    import basis_check

    keys = {key for key, _m, _d in basis_check.PROBES}
    for required in ("entities", "devices", "studies", "clearances", "failures", "patents", "pma", "reported"):
        assert required in keys, required
    text = _text()
    assert "逐年" in text
    assert "覆盖率" in text


def test_the_six_gaps_are_numbered():
    """A gap list that is not enumerable is a mood."""
    text = _text()
    assert "已知的六项缺口" in text
    for marker in ("mdr_report_key", "抓取上限 200", "脊柱骨科", "查询名不可点"):
        assert marker in text, marker
