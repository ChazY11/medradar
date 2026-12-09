r"""A recall history is the risk side of the same join as the trial count.

Round 446. Founder deliverable 「用户能将事件与已有研究证据关联」, risk half: how often a firm is the **recalling
party**. `device/recall` is on the same host as the 510(k) lane and holds **59,937** records; measured 2026-12-08,

    MEDTRONIC            1,938   newest 2026-10-14
    BOSTON SCIENTIFIC    1,466   newest 2026-10-22
    ABBOTT                 916   newest 2007-07-18

That is what a development director reads a merger against: the company buying a product line is also the company with
a recall history.

**Three measurements changed the implementation before it shipped.**

1. **A one-word name is not automatically too generic.** The first rule was 「two tokens or nothing」, which threw away
   **MEDTRONIC** - a perfectly specific one-word company - while correctly rejecting **SOLUTIONS**. The rule is now a
   list of category words, and `_name_is_specific` is the one place it lives.
2. **`limit=1` returns the first record, not the newest.** Without `sort=event_date_initiated:desc`,
   `recalls_newest` for MEDTRONIC came back **2011-01-20** against a database whose newest event is 2026-11-05 - a
   wrong date printed with the same confidence as a right one.
3. **The window must be stated.** The count spans the whole database, so 「1,466 次」 alone reads as recent - the same
   error as printing 14 devices when the prefix holds 4,457. The page prints 全部历史 and the newest date.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402

_SPEC = importlib.util.spec_from_file_location("daily_collect_under_test", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dc)


def _item(recalls: int = 1466, newest: str = "2026-10-22"):
    return {"event_id": "a", "kind": "merger", "importance": 4, "title": "X", "summary": "",
            "entity_name": "BOSTON SCIENTIFIC", "entity_duns": "021717889",
            "entity_context": {"devices": 11596, "codes": 108, "name": "BOSTON SCIENTIFIC CORPORATION",
                               "trials": 540, "recalls": recalls, "recalls_newest": newest}}


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_the_row_names_the_recall_count_and_the_window():
    out = _text(daily._archive_block(_item()))
    assert "1,466" in out
    assert "全部历史" in out
    assert "2026-10-22" in out


def test_the_window_is_never_implied():
    """「1,466 次」 alone reads as recent; the sentence must say the count spans the database."""
    out = _text(daily._archive_block(_item()))
    assert "不是近期" in out
    assert "按召回方名称匹配" in out


def test_zero_does_not_claim_a_clean_record():
    """Round 569. The guard is the same as round 568's for trials: a bare 「0 条」 would read as 「never recalled」,
    when the name match is what returned nothing — a subsidiary files under its own name.

    What changed is silence. Measured 2026-12-09 on `/`: every visible row carried a recall count (1,466 / 33 / 7);
    a row with a clean record printed no line at all, which is indistinguishable from a query that never ran. The
    page now says zero *and* the window, which is the reassurance reading a reader wants for a merger.
    """
    out = daily._archive_block(_item(recalls=0))
    assert "<b>0</b> 条" in out, "zero is a measurement and should be printed as one"
    # Round 570: shortened from a double negative to a plain qualifier - it is printed on every clean record.
    assert "子公司可能记在别的名字下" in out, "and it must not read as a clean record"


def test_a_one_word_company_is_specific_unless_it_is_a_category_word():
    """The measured pair: MEDTRONIC must pass and SOLUTIONS must not."""
    assert dc._name_is_specific("MEDTRONIC")
    assert not dc._name_is_specific("SOLUTIONS")
    assert not dc._name_is_specific("HEALTH")
    assert dc._name_is_specific("BOSTON SCIENTIFIC")


def test_the_query_asks_for_the_newest_not_the_first():
    """Measured: without the sort, MEDTRONIC's newest came back as 2011-01-20."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert "sort=event_date_initiated:desc" in source


def test_a_failed_call_leaves_no_claim():
    """`{}` means the page prints nothing; a zero would be a claim the source did not make."""
    assert dc._recall_count("SOLUTIONS") == {}
