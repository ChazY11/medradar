r"""Audit 13/20 - the map warned about CONFIRMED vs TOPIC_RELATED, then showed only TOPIC_RELATED.

`/map` is well written: it names the confirmation levels, says TOPIC_RELATED is weaker, states the time semantics,
and gives the node and edge counts. Measured 2026-12-06:

    map_page.json      16 topics · 48 company-topic entries · 135 evidence rows
    those 135 rows     **all TOPIC_RELATED, not one CONFIRMED**
    of the 48 entries  **1** carries a reported capability (Philips / ai_clinical_decision_support, caps = 1)
    graph.db behind it 144,498 edges: **57,490 CONFIRMED (39.8%)**, 86,786 TOPIC_RELATED, 222 CANDIDATE

So the distinction is real, the graph has plenty of the strong kind, and **this page has none of it to show.** That is
not a display bug: `classify.py` says 「hit on a regulatory record stays TOPIC_RELATED: a clearance is not an
algorithm」, which is a good rule and was nowhere on the page.

**The absence of that rule left the warning abstract.** A reader was told two things differ, without being told that
only one of them is present - which is the same shape as round 12, where the split existed in the data and not in the
sentence.

The page now says it in as many words:

    这一页现在一条 CONFIRMED 都没有。48 个「公司在做某主题」条目里，只有 1 家报了 1 项公司自报能力
    ——那才是能走到 CONFIRMED 的东西。其余全部是 TOPIC_RELATED：一个批文里有这个主题的词，不等于这台设备
    有这个能力，所以按规则它只能停在弱的那一级。要让这里出现 CONFIRMED，需要公司自己声称的能力，
    不是再多抓多少份批文。

Every figure is computed from the payload (`reported_capabilities_total`, the company lists), not typed.

**And a process note**: the first insertion landed in a different function because the assignment `body = f` followed
by three quotes and `<section class="he` was unique in the file - at line 352, not at the map's body. The
`NameError` at render time is what caught it. The second attempt *moved* the block rather than re-inserting it,
which is the cheaper recovery.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "medradar" / "radar" / "pages.py"


def _source() -> str:
    return PAGES.read_text(encoding="utf-8")


def test_the_page_says_it_has_no_confirmed_rows():
    source = _source()
    assert "这一页现在还没有一条「已确认（公司自报）」证据" in source


def test_the_rule_that_explains_why_is_on_the_page():
    """A clearance is not an algorithm - the rule that makes every row TOPIC_RELATED.

    Round 554b tightened the sentence from 「一个批文里有这个主题的词，不等于这台设备有这个能力」 to
    「批文里出现这个主题的词，不等于这台设备有这个能力」 to buy a line on a phone screen, where the block sits above
    content that must stay visible. The rule is identical; the assertion now checks the rule's three parts rather than
    one phrasing of it, so a future tightening does not have to choose between two words and a red test.
    """
    source = _source()
    assert "批文" in source
    assert "不等于这台设备有这个能力" in source
    assert "TOPIC_RELATED" in source


def test_the_counts_are_computed_not_typed():
    source = _source()
    block = source[source.index("Round 344"):]
    block = block[:block.index("body = f\"\"\"")]
    code = "\n".join(line for line in block.splitlines() if not line.lstrip().startswith("#"))
    assert "reported_capabilities_total" in code
    assert "1 家报了 1 项" not in code, "the figures must not be typed into the f-string"


def test_the_definition_lives_before_its_use():
    """The first attempt put it in another function and the page raised NameError."""
    source = _source()
    assert source.index("_confirmation_note = (") < source.index("{_confirmation_note}")


def test_the_measurement_is_recorded_with_both_sides():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "57,490 CONFIRMED" in source
    assert "all TOPIC_RELATED, not one CONFIRMED" in source


def test_rendered_map_uses_chinese_labels_not_raw_codes():
    from medradar.radar.pages import map_page, topic_page

    payload = {"topics": [{
        "topic_id": "monitoring", "label_zh": "患者监测", "label_en": "Patient Monitoring",
        "description": "demo", "product_codes": ["MHX"],
        "companies": [{"display_name": "Acme", "label_zh": "Acme", "evidence_total": 1,
                       "evidence": [{"source_url": "https://example.org/e", "title": "Malfunction record",
                                     "source": "openfda_maude", "confirmation": "TOPIC_RELATED",
                                     "record_type": "regulatory_record"}]}]}],
        "counts": {"topics": 1}}
    html = map_page(payload=payload)
    assert "主题相关（文本规则关联）" in html
    assert "FDA MAUDE 失效报告" in html
    for raw in ("TOPIC_RELATED", "CONFIRMED", "openfda_maude", "regulatory_record"):
        assert raw not in html, raw
    detail = topic_page(payload=payload, topic_id="monitoring", data={})
    assert "监管记录" in detail and "主题相关（文本规则关联）" in detail
    for raw in ("TOPIC_RELATED", "openfda_maude", "regulatory_record"):
        assert raw not in detail, raw
