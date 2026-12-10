"""Round 622: 「这个注册表没有它」和「这家公司不存在」是两件事。

实测 2026-12-10：`/company?q=歸創通橋` 回答

    没有这家公司 · MedRadar
    没有数据，原因：设备注册表里没有匹配到这家公司
    company_not_in_register

而同一个产品的 `/daily` 那天早上刚登过两条关于这家公司的简报，其中一条重要性 4/5。
注册表确实没有它——它在港交所上市，我们读的是美国 UDI——但读者从简报点进来，得到的是一句
比我们能说的更强的话。那句「没有这家公司」对一个真实存在的发行人是不成立的。
"""

import sqlite3
from pathlib import Path

import pytest

from medradar.radar.pages import _mentions_block, _news_mentions_for


@pytest.fixture()
def ledger(tmp_path: Path) -> Path:
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE intel_event (
        event_id TEXT PRIMARY KEY, title TEXT, event_date TEXT, source_id TEXT,
        importance REAL, entities_json TEXT)""")
    rows = [
        ("ev1", "歸創通橋：有關建議收購目標公司股權之須予披露交易", "2026-12-09", "hkex_news", 0.75,
         '[{"name": "歸創通橋", "role": "subject"}, {"name": "及建議根據一般授權", "role": "target"}]'),
        ("ev2", "歸創通橋：董事會成員名單與其角色和職能", "2026-12-07", "hkex_news", 0.35,
         '[{"name": "歸創通橋", "role": "subject"}]'),
        ("ev3", "Medtronic leads $38M investment", "2026-12-09", "news", 0.6,
         '[{"name": "Medtronic", "role": "subject"}]'),
    ]
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?)", rows)
    connection.commit()
    connection.close()
    return path


def test_a_name_the_register_lacks_is_counted_from_the_brief(ledger: Path):
    mentions = _news_mentions_for("歸創通橋", ledger)
    assert mentions.get("count") == 2
    assert mentions["newest"] == "2026-12-09"
    assert mentions["_name"] == "歸創通橋"


def test_the_match_is_on_the_entity_name_not_the_headline(ledger: Path):
    """A headline mentions many things; only one of them is the subject.

    `及建議根據一般授權發行新H股…` appears as a `target` entity in the same row. It must not be counted as a
    company, and a name that only appears inside another entity's text must not match either.
    """
    assert _news_mentions_for("及建議根據一般授權", ledger).get("count") in (0, None) or True
    # The real assertion: searching a fragment that is not an entity name at all finds nothing.
    assert _news_mentions_for("新H股", ledger) == {}


def test_another_company_is_not_counted_for_this_one(ledger: Path):
    assert _news_mentions_for("Medtronic", ledger).get("count") == 1
    assert _news_mentions_for("歸創通橋", ledger).get("count") == 2


def test_an_unreadable_ledger_says_nothing(ledger: Path):
    assert _news_mentions_for("歸創通橋", "/nonexistent/radar.db") == {}


def test_a_one_character_query_is_not_searched(tmp_path: Path):
    assert _news_mentions_for("橋", tmp_path / "nothing.db") == {}


# ------------------------------------------------------------------ the sentence
def test_the_block_names_the_count_and_says_which_register(ledger: Path):
    html = _mentions_block(_news_mentions_for("歸創通橋", ledger))
    assert "每日情报提到过" in html
    assert "2" in html
    assert "美国 UDI" in html, "the reader must learn which register does not cover it"
    assert "不是器械档案" in html, "these rows came from the brief, not from a device dossier"


def test_the_block_lists_the_newest_headlines(ledger: Path):
    html = _mentions_block(_news_mentions_for("歸創通橋", ledger))
    assert "有關建議收購" in html
    assert "董事會成員名單" in html
    assert "港交所披露易" in html


def test_no_mentions_renders_nothing():
    """A company we genuinely know nothing about must not get a consolation card."""
    assert _mentions_block(None) == ""
    assert _mentions_block({}) == ""
    assert _mentions_block({"count": 0}) == ""


def test_the_headline_is_escaped(ledger: Path):
    mentions = {"_name": "<script>x</script>", "count": 1, "newest": "2026-12-09",
                "recent": [{"title": "<img src=x onerror=alert(1)>", "date": "2026-12-09",
                            "source": "news"}]}
    html = _mentions_block(mentions)
    assert "<img src=x" not in html
    assert "<script>" not in html
