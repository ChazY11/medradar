"""A zero that means "we never looked" must not look like a zero that means "there are none".

Round 225. K-32 measured that five of the ten groups have no trial query key, so `groups._queries` returns
an empty list for them. The page then printed:

    试验按 0 个查询名检索，已抓到 0 个不同的试验（官方自报合计 0，其中 0 个查询名已抓满）

Every clause of that is arithmetically true and the whole sentence is a lie about the register. It reads as
"this group runs no trials"; the fact is "we never searched for them". An empty table underneath made it
worse, because an empty table looks like a table with nothing in it rather than a question not asked.

The block now names the situation, says which of the two readings applies, and explains why the search names
are missing (registered sponsors are written "Medtronic - MITG", not as legal entities).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import group_page  # noqa: E402

GROUP = SimpleNamespace(label="碧迪", english="Becton Dickinson", note="")
ENTITIES = [{"name": "BARD ACCESS SYSTEMS, INC.", "devices": 4172}]


def _text(queries, studies) -> str:
    html = group_page(data={
        "group": GROUP, "available": True, "entities": ENTITIES, "queries": queries,
        "studies": studies, "reported": 0, "devices": 4172,
        "complete_keys": 0, "complete_count": 0,
    })
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.split("<body")[-1]))


def test_no_query_key_says_we_never_looked():
    text = _text([], 0)
    assert "还没有配置试验检索名" in text
    assert "我们没查过" in text
    assert "不是「它没有在研试验」" in text


def test_configured_query_keys_do_not_get_that_sentence():
    text = _text([{"key": "BARD ACCESS", "studies": 120, "reported": 120, "fetched": 120,
                   "complete": True, "generic": False}], 120)
    assert "还没有配置试验检索名" not in text


def test_the_empty_table_is_replaced_by_the_explanation():
    """An empty table reads as "no rows"; the note must be what a reader sees instead."""
    def tables(queries, studies) -> int:
        html = group_page(data={
            "group": GROUP, "available": True, "entities": ENTITIES, "queries": queries,
            "studies": studies, "reported": 0, "devices": 4172,
            "complete_keys": 0, "complete_count": 0,
        })
        return html.count("<table")

    one = [{"key": "BARD ACCESS", "studies": 120, "reported": 120, "fetched": 120,
            "complete": True, "generic": False}]
    # the entity table is always present; the query table is the second one, and only when there are keys
    assert tables(one, 120) == 2
    assert tables([], 0) == 1, "an empty query table was rendered anyway"


def test_the_legal_entity_table_is_still_there():
    """The fix must not swallow the rest of the page."""
    text = _text([], 0)
    assert "BARD ACCESS SYSTEMS, INC." in text
    assert "4,172" in text
