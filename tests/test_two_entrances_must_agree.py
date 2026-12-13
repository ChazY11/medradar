"""R133: 同一个中文词在两个入口给出相反答案 - 「站内搜索坏了」就是这么产生的.

Founder report, 2026-12-13: 「我直接在里面搜，我是完全搜不到任何东西」.

Measured against production:

```
/search?q=起搏器   -> 303 /answer?q=pacemaker&alias=起搏器 · 「pacemaker 在四条线上共 54 处命中」
/device?q=起搏器   -> 200 · 「没有找到「起搏器」」· 「「起搏器」不像 K 号、DI、DUNS…」
/device?q=血糖仪   -> 200 · 「没有找到「血糖仪」」
```

The alias table that answers the first one existed all along (`CATEGORY_ALIASES`, 26 entries); `/device` only ever tried the
**company** table. So the same word had one working entrance and one dead end - and the dead end's message blamed the reader
(「不像 K 号」) instead of offering the next step.
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.aliases import lookup_category  # noqa: E402


def test_a_chinese_category_word_resolves_to_the_english_term_the_register_uses():
    assert lookup_category("起搏器") == [{"chinese": "起搏器", "english": "pacemaker"}]
    # 「血糖仪」是读者的说法；表里原先只有「血糖监测」，实测仍然是死胡同（Round 1906）。
    assert lookup_category("血糖仪") == [{"chinese": "血糖仪", "english": "glucose meter"}]
    assert lookup_category("血糖监测") == [{"chinese": "血糖监测", "english": "glucose monitoring"}]


def test_longer_chinese_words_still_win_after_the_synonyms_were_added():
    """「连续血糖监测」同时含「血糖监测」与「连续血糖」（等长 4 字），两条都应命中，CGM 不得被吞掉。"""
    hits = lookup_category("连续血糖监测")
    english = [hit["english"] for hit in hits]
    assert "continuous glucose monitoring" in english
    assert "glucose monitoring" in english
    assert english[0] == "glucose monitoring", "等长时保留表内顺序，最长优先规则本身没有改变"


def test_the_longer_category_wins_so_心脏支架_is_not_answered_as_支架():
    hits = lookup_category("心脏支架")
    assert hits[0]["english"] == "stent"
    assert hits[0]["chinese"] == "心脏支架"


def test_a_word_outside_the_table_returns_nothing_rather_than_a_guess():
    """The table is 26 hand-written entries; outside it the honest answer is still a miss."""
    assert lookup_category("量子点荧光内窥") == []
    assert lookup_category("") == []


def test_the_device_page_helper_returns_the_same_answer_as_the_search_page():
    """Both entrances must agree; the helper exists so `/device` cannot drift from `/search`."""
    from medradar.radar.pages import _category_hints

    assert _category_hints("起搏器") == lookup_category("起搏器")
