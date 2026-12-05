"""The front door must state what the site holds before it asks for a query.

Why this file exists
--------------------
`tools/verdict_sweep.py` measured **15 of 16 pages** carrying a `.verdict` block - the shared
component the theme styles as "the answer" - and the homepage was the one without it. It had the
numbers all along, in a row of stat cards *below* the search box, so the first thing a reader met
was an input field with no statement of what it would answer.

The same figures moved above the form, stated as a sentence. Two failure modes are pinned here
because both are easy to reintroduce:

* a count that could not be read arrives as `None`, and `n(None)` renders an em dash. The strip
  below already refuses to print "失效记录 0" about a corpus holding 348,742 of them - the first
  sentence must not be the one place that slips;
* with nothing readable at all, the verdict is omitted rather than rendered empty, because an
  answer-shaped block containing no answer is worse than no block.
"""

from __future__ import annotations

from medradar.radar.pages import _landing_verdict, landing

FULL = {"设备注册": 5286601, "批文语料": 176240, "失效记录": 348742,
        "在研试验": 7356, "专利": 841, "论文索引": 785000}


def test_the_landing_page_carries_a_verdict_block():
    html = landing(stats=FULL, examples=[("K213506", "按 K 号")])
    assert 'class="verdict"' in html


def test_the_verdict_puts_numbers_before_the_instruction():
    text = _landing_verdict(FULL)
    assert text.startswith('<p class="verdict">这个库现在有')
    # the first number appears before the verb that tells the reader what to type
    assert text.index("5,286,601") < text.index("输入一个")


def test_an_unreadable_count_is_skipped_not_shown_as_zero():
    text = _landing_verdict({"设备注册": None, "批文语料": 176240, "失效记录": None,
                             "在研试验": 7356})
    assert "176,240" in text and "7,356" in text
    assert "设备注册" not in text and "失效记录" not in text


def test_no_readable_counts_means_no_verdict_at_all():
    assert _landing_verdict({"设备注册": None, "批文语料": None}) == ""


def test_the_verdict_stays_short():
    """It is a sentence in front of a form, not a paragraph: four figures is the cap."""
    text = _landing_verdict(FULL)
    assert text.count("<b>") == 4
