r"""MedRadar Voices — directive 004's first round: real collection, five-way tags, no bought services.

Founder directive 004 (2026-12-07) widened the monitored object from companies, regulators, papers and patents to
**the person**: 那些正在改变医疗器械行业的人正在研究什么、思考什么、解决什么问题. The principle comes from
`Follow Builders, Not Influencers` — track people who build products and hold original opinions, not accounts that
republish.

**The boundary this collector keeps.** That project fetches YouTube transcripts through Supadata (paid) and X posts
through the official API. The directive says 未经授权不得购买服务或绕过限制, so every source here is an RSS or Atom feed
the author publishes themselves. A test asserts the registry contains no paid or social endpoint.

**Three defects found by running it, each measured:**

1. `cutoff = since or today` asked for items published **today**; on 2026-12-07 no feed had any, and the run reported
   `7/7 sources ok · 0 items` — which reads as a dead pipeline, not an empty day. The default now looks back a week.
2. `_TAG_RE` treated `<![CDATA[title]]>` as a tag and deleted it, so every Substack item came back with an empty
   title and was filtered out: thedevicefiles parsed **20 items and kept 0**. CDATA is unwrapped first now.
3. Dates arrive in two shapes - `2026-12-04` from openFDA, `Wed, 02 Dec 2026 13:02:14 GMT` from Substack. Parsing
   only the first left three of the best person sources with `last_seen: —`.

Measured after the fixes, 2026-12-07: **7/7 sources ok · 6 items · 19 tagged points**, `2939 prompt + 2107 completion`
tokens in one pass.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLLECTOR = ROOT / "tools" / "voices_collect.py"

_spec = importlib.util.spec_from_file_location("voices_collect_under_test", COLLECTOR)
voices = importlib.util.module_from_spec(_spec)
sys.modules["voices_collect_under_test"] = voices
_spec.loader.exec_module(voices)


# ------------------------------------------------------------------------------------------------ the registry


def test_every_registered_voice_has_a_verifiable_profile():
    """Founder requirement: 为每个监测对象建立可核验的人物档案."""
    for voice in voices.VOICES:
        assert voice.key and voice.name and voice.role and voice.organisation
        assert voice.feed.startswith("https://"), voice.key
        assert voice.channel in ("substack", "blog", "podcast", "media"), voice.key
        assert voice.access, voice.key


def test_the_registry_names_only_free_open_feeds():
    """未经授权不得购买服务或绕过限制 — no paid transcript service, no social API, no scraping behind a login."""
    forbidden = ("supadata", "api.twitter", "x.com/", "twitter.com", "youtube.com", "patreon.com")
    for voice in voices.VOICES:
        lowered = voice.feed.lower()
        for bad in forbidden:
            assert bad not in lowered, f"{voice.key} points at {bad}, which needs credentials or a paid plan"


def test_no_two_voices_share_a_feed():
    feeds = [voice.feed for voice in voices.VOICES]
    assert len(feeds) == len(set(feeds))


def test_the_fields_match_the_founder_list():
    for name in ("医疗影像", "生命监护", "麻醉", "呼吸", "内窥镜", "介入器械", "医疗机器人", "IVD", "医疗AI"):
        assert name in voices.FIELDS, name


# -------------------------------------------------------------------------------------------------- parsing


def test_cdata_is_unwrapped_before_tags_are_stripped():
    """The bug that silently emptied every Substack item."""
    assert voices._text("<![CDATA[A Warning to Wearable Neurostim]]>") == "A Warning to Wearable Neurostim"


def test_plain_text_survives_tag_stripping():
    assert voices._text("<p>hello <b>world</b></p>") == "hello world"


def test_entities_are_unescaped():
    assert "&" in voices._text("A &amp; B")


def test_both_timestamp_shapes_parse():
    assert voices._iso("2026-12-04") == "2026-12-04"
    assert voices._iso("Wed, 02 Dec 2026 13:02:14 GMT") == "2026-12-02"
    assert voices._iso("Wed, 02 Dec 2026 13:02:14 +0000") == "2026-12-02"


def test_an_unreadable_date_is_empty_not_a_guess():
    assert voices._iso("") == ""
    assert voices._iso("last Tuesday") == ""


def test_rss_items_are_split():
    feed = ("<rss><channel>"
            "<item><title><![CDATA[First]]></title><link>https://a/1</link>"
            "<pubDate>Wed, 02 Dec 2026 13:02:14 GMT</pubDate>"
            "<description><![CDATA[body one]]></description></item>"
            "<item><title>Second</title><link>https://a/2</link>"
            "<pubDate>2026-12-01</pubDate><description>body two</description></item>"
            "</channel></rss>")
    items = voices._items(feed)
    assert [item["title"] for item in items] == ["First", "Second"]
    assert items[0]["url"] == "https://a/1"
    assert voices._iso(items[0]["published"]) == "2026-12-02"


def test_atom_entries_are_split():
    feed = ("<feed><entry><title>Only</title>"
            "<link href=\"https://b/1\"/>"
            "<published>2026-12-03T00:00:00Z</published>"
            "<summary>body</summary></entry></feed>")
    items = voices._items(feed)
    assert len(items) == 1
    assert items[0]["title"] == "Only"
    assert items[0]["url"] == "https://b/1"


def test_an_item_without_a_title_is_dropped():
    feed = "<rss><channel><item><link>https://a/1</link></item></channel></rss>"
    assert voices._items(feed) == []


# ----------------------------------------------------------------------------------------------- the tags


def test_the_five_tags_are_declared_with_labels():
    for tag in ("fact", "opinion", "prediction", "analysis", "lead"):
        assert tag in voices.TAGS
        assert voices.TAG_LABEL[tag]


def test_the_model_is_never_asked_for_analysis():
    """`analysis` is MedRadar's own reading; letting the model write it would make our view look like the source's."""
    assert "不许使用 analysis 标签" in voices.INSTRUCTION
    assert "MedRadar 自己的分析由我们另外生成" in voices.INSTRUCTION


def test_the_instruction_forbids_promoting_an_opinion_to_a_fact():
    assert "作者引用自己公司产品时标 opinion，不标 fact" in voices.INSTRUCTION


def test_the_instruction_prefers_an_empty_answer_over_a_padded_one():
    assert "宁可空，不要凑" in voices.INSTRUCTION


def test_the_default_window_looks_back_not_at_today():
    """`cutoff = since or today` reported 7/7 sources ok and 0 items, which reads as a dead pipeline."""
    source = COLLECTOR.read_text(encoding="utf-8")
    assert "DEFAULT_LOOKBACK_DAYS = 7" in source
    # The old form survives in the comment that explains it, so assert on the assignments, not on the text.
    assignments = [line.strip() for line in source.splitlines() if line.strip().startswith("cutoff = ")]
    assert assignments, "there should be exactly one cutoff assignment"
    assert all("LOOKBACK" in line for line in assignments), assignments
