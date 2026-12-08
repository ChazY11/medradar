r"""A position is only useful if it can be clicked.

Round 435. Round 433 put the positions of the important items in the opening sentence - 「3 条标了 4 分及以上的重要变化，
其中 3 条是新的（在第 1、15、23 位）」 - which tells a reader with ten minutes that something is worth scrolling for,
and then makes them scroll through thirteen routine clearances to find it.

Measured 2026-12-08: the important items sat at positions 1, 15 and 23 of 35. Telling a reader the number without
letting them use it is half a feature.

`event_id` is already stable and unique within a brief, so the anchor costs nothing, survives a re-render, and does
not depend on list position (which changes as the collector re-sorts).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(event_id: str = "aaa111bbb2", importance: int | None = 4,
          repeat: str | None = None):
    return {"entity_name": "X CORP", "kind": "merger", "importance": importance,
            "repeat_of": repeat, "event_id": event_id, "title": "t", "summary": "s"}


def test_the_position_is_a_link_to_that_item():
    items = [_item("aaa111bbb2"), _item("bbb222ccc3", importance=2), _item("ccc333ddd4")]
    out = daily._important_note(items)
    assert 'href="#eaaa111bbb2"' in out
    assert 'href="#eccc333ddd4"' in out
    assert 'href="#ebbb222ccc3"' not in out, "a routine item must not be linked"


def test_the_anchor_the_note_points_at_is_the_anchor_the_item_renders():
    """The two halves are produced by different functions; a mismatch is a link to nowhere."""
    item = _item("deadbeef01")
    note = daily._important_note([item, _item("1111111111")])
    rendered = daily._item(item, "2026-12-08")
    targets = re.findall(r'href="#(e[^"]+)"', note)
    ids = re.findall(r'id="(e[^"]+)"', rendered)
    assert ids, "the list item must carry an id"
    assert all(target in ids for target in targets if target.startswith("edea"))


def test_the_id_is_short_and_safe():
    """A 16-hex event id is fine; the anchor keeps ten characters so the HTML stays readable."""
    rendered = daily._item(_item("deadbeef01234567"), "2026-12-08")
    match = re.search(r'id="(e[^"]+)"', rendered)
    assert match
    assert len(match.group(1)) == 11, "e + ten characters"


def test_an_item_without_an_event_id_gets_no_id_and_no_link():
    """A relay row or a hand-written one must not produce `id="e"`, which every such row would share."""
    bare = {k: v for k, v in _item().items() if k != "event_id"}
    assert 'id="e"' not in daily._item(bare, "2026-12-08")
    assert 'href="#e"' not in daily._important_note([bare, _item("2222222222")])
