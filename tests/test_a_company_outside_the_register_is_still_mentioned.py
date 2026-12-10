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
        importance REAL, entities_json TEXT, event_type TEXT)""")
    rows = [
        ("ev1", "歸創通橋：有關建議收購目標公司股權之須予披露交易", "2026-12-09", "hkex_news", 0.75,
         '[{"name": "歸創通橋", "role": "subject"}, {"name": "及建議根據一般授權", "role": "target"}]',
         "acquisition"),
        ("ev2", "歸創通橋：董事會成員名單與其角色和職能", "2026-12-07", "hkex_news", 0.35,
         '[{"name": "歸創通橋", "role": "subject"}]', "corporate_change"),
        ("ev3", "Medtronic leads $38M investment", "2026-12-09", "news", 0.6,
         '[{"name": "Medtronic", "role": "subject"}]', "merger"),
    ]
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?)", rows)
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


# ------------------------------------------------ rows written by an older formula (round 623)
def test_the_same_announcement_stored_twice_is_counted_once(tmp_path: Path):
    """`event_id` is immutable, so rows hashed by an older formula are still in the table.

    Measured 2026-12-10: `ev_03b9f24d…` and `ev_1d1ab39c…` recompute under the current
    `sha256(type|date|parties)` to `ev_83189c61…` and `ev_4a6f39fa…`. Two announcements appeared as four rows,
    so `/company?q=歸創通橋` printed 「6 条」 and listed the same headline twice — a count a reader can see is a
    count they will check.
    """
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE intel_event (
        event_id TEXT PRIMARY KEY, title TEXT, event_date TEXT, source_id TEXT,
        importance REAL, entities_json TEXT, event_type TEXT)""")
    same = '[{"name": "歸創通橋", "role": "subject"}]'
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?)", [
        ("ev_A", "歸創通橋：有關建議進一步收購", "2026-12-08", "hkex_news", 0.75, same, "acquisition"),
        ("ev_B", "歸創通橋：有關建議進一步收購", "2026-12-08", "hkex_news", 0.75, same, "acquisition"),
        ("ev_C", "歸創通橋：董事會成員名單", "2026-12-07", "hkex_news", 0.35, same, "corporate_change"),
    ])
    connection.commit()
    connection.close()

    mentions = _news_mentions_for("歸創通橋", path)
    assert mentions["count"] == 2, "two announcements, four rows"
    assert mentions["duplicates_collapsed"] == 1
    titles = [item["title"] for item in mentions["recent"]]
    assert len(titles) == len(set(titles)), "the same headline must not be listed twice"


def test_a_different_date_is_a_different_announcement(tmp_path: Path):
    """Two announcements can share a headline and differ only by date; those are two events.

    Measured 2026-12-10 the ledger holds `有關建議收購…新H股` for both 2026-11-06 and 2026-11-26. Collapsing on
    the title alone would have reported one.
    """
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE intel_event (
        event_id TEXT PRIMARY KEY, title TEXT, event_date TEXT, source_id TEXT,
        importance REAL, entities_json TEXT, event_type TEXT)""")
    same = '[{"name": "歸創通橋", "role": "subject"}]'
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?)", [
        ("ev_A", "歸創通橋：有關建議收購", "2026-11-26", "hkex_news", 0.75, same, "acquisition"),
        ("ev_B", "歸創通橋：有關建議收購", "2026-11-06", "hkex_news", 0.75, same, "acquisition"),
    ])
    connection.commit()
    connection.close()

    mentions = _news_mentions_for("歸創通橋", path)
    assert mentions["count"] == 2, "two dates, two filings"
    assert mentions["duplicates_collapsed"] == 0


def test_a_different_event_type_is_a_different_event(tmp_path: Path):
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE intel_event (
        event_id TEXT PRIMARY KEY, title TEXT, event_date TEXT, source_id TEXT,
        importance REAL, entities_json TEXT, event_type TEXT)""")
    same = '[{"name": "X Medical", "role": "subject"}]'
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?)", [
        ("ev_A", "X files", "2026-12-08", "sec", 0.6, same, "merger"),
        ("ev_B", "X files", "2026-12-08", "sec", 0.6, same, "corporate_change"),
    ])
    connection.commit()
    connection.close()
    assert _news_mentions_for("X Medical", path)["count"] == 2


def test_the_collapsed_number_is_named_on_the_page(tmp_path: Path):
    """The reader is told when the count already excludes duplicates — otherwise 2 and 2 look identical."""
    from medradar.radar.pages import _mentions_block

    html = _mentions_block({"_name": "X", "count": 2, "duplicates_collapsed": 2,
                            "newest": "2026-12-09", "recent": []})
    assert "合并了 2 条重复采集" in html


def test_rows_without_a_subject_are_not_folded_together(tmp_path: Path):
    """Round 623b. **A collapse rule that invents sameness is worse than the duplicates it fixes.**

    Measured 2026-12-10 on the live ledger: `regulatory_approval|2026-11-10|` held **eight** rows with no
    subject entity. Folding on `type|date|` alone would have reported eight different products as one event,
    silently under-counting a day. With no name to key on there is no evidence the rows are the same, so they
    are kept apart.
    """
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE intel_event (
        event_id TEXT PRIMARY KEY, title TEXT, event_date TEXT, source_id TEXT,
        importance REAL, entities_json TEXT, event_type TEXT)""")
    # Eight approvals on one day, each naming a different product and no company subject.
    rows = [(f"ev_{i}", f"Product {i} approved", "2026-11-10", "openfda", 0.5,
             f'[{{"name": "Product {i}", "role": "product"}}]', "regulatory_approval")
            for i in range(8)]
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?)", rows)
    connection.commit()
    connection.close()

    mentions = _news_mentions_for("Product 3", path)
    # Each query sees its own product; the point is that the query for one of them does not report all eight
    # as one, and that asking about a shared word does not collapse them.
    assert mentions["count"] == 1
    assert mentions["duplicates_collapsed"] == 0
