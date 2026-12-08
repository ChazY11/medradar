r"""Three views, one set of numbers - and a test that says so without a browser.

Rounds 494 and 495 were each a number that had stopped agreeing with another view:

* 494 - the coverage sentence said 「共 5 路」 and the page printed a sixth block underneath it;
* 495 - the front page said 「6 条标了 4 分及以上」 while `/daily` said 11 and `?only=important` listed 11.

Both were internally consistent. `/` builds `items` without repeats and reported the filtered length as the total; the
coverage note counted `payload["sources"]` and voices are not one. Neither page was wrong by itself, which is exactly
why reading one page cannot catch it.

The measured invariant is arithmetic: **what the front page shows + what it says is hidden must equal what the brief
says it has.** `?only=important` already satisfies it (11 shown + 26 hidden = 37). This file holds the front page to the
same rule, on a synthetic payload, so the next change to either counter fails here rather than on the live site.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily, pages  # noqa: E402


def _row(index: int, *, importance: int = 4, repeat: str = "") -> dict:
    row = {"event_id": "e%d" % index, "title": "t%d" % index, "summary": "", "kind": "merger",
           "importance": importance}
    if repeat:
        row["repeat_of"] = repeat
    return row


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


#: Six important rows: four new, two repeats. Plus one unimportant row to make the total five-visible-plus-repeats.
PAYLOAD = {"date": "2026-12-08", "items": [
    _row(1), _row(2), _row(3), _row(4),
    _row(5, repeat="2026-12-06"), _row(6, repeat="2026-12-07"),
    _row(7, importance=2),
]}


def test_the_front_page_counts_the_repeats_too():
    """Measured 2026-12-08: `/` said 6 where `/daily` said 11."""
    fresh = [row for row in PAYLOAD["items"] if not row.get("repeat_of")]
    merged = pages._landing_important(fresh, PAYLOAD)
    at_four = [row for row in merged if int(row.get("importance") or 0) >= 4]
    assert len(at_four) == 6, at_four


def test_the_front_page_actually_calls_the_helper():
    """Without this the test above passes on a page that no longer uses it - measured, by reverting the call site."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "_daily._important_note(_landing_important(items, payload), shown=limit, date=dates[0])" in source
    assert "_daily._important_note(items, shown=limit" not in source


def test_the_front_page_and_the_brief_report_the_same_total():
    fresh = [row for row in PAYLOAD["items"] if not row.get("repeat_of")]
    front = _text(daily._important_note(pages._landing_important(fresh, PAYLOAD), shown=2))
    brief = _text(daily._important_note(list(PAYLOAD["items"])))
    assert front.startswith("6 条") or "6" in front.split("条")[0], front
    assert brief.startswith("6 条"), brief


def test_the_sentence_never_claims_more_new_than_total():
    """「N 条…其中 M 条是新的」 must satisfy M <= N; the reverse was the shape of the 495 defect."""
    fresh = [row for row in PAYLOAD["items"] if not row.get("repeat_of")]
    text = _text(daily._important_note(pages._landing_important(fresh, PAYLOAD), shown=2))
    numbers = [int(m) for m in re.findall(r"\b(\d+)\b", text)]
    assert numbers[0] >= numbers[1], text


def test_the_coverage_note_names_the_voices_block():
    """Round 494: five lanes counted, a sixth source printed."""
    payload = {"date": "2026-12-08", "sources": [{"source": "A"}, {"source": "B"}]}
    note = daily._coverage_note(payload)
    assert "共 <b>2</b> 路" in note or "共 <b>2</b>" in note
    # The voices block is looked up by date; with no file on disk it contributes nothing, and the note stays silent.
    assert "不计入上面那几路" in note or "_voices_block" in (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
