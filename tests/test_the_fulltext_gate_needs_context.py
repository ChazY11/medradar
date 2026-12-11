"""R76: the full-text gate - and why "the brand appears in the body" is not enough on its own.

Measured on production 2026-12-11, 5 random `REACHABLE_NAME` dossiers, 2 records each, real PMC full text:

```
标题里点名这台器械：        1/4
标题或摘要里点名：          2/4
有全文（PMC）：             4/4
正文里点名（去参考文献）：  2/2
正文里品牌词与厂商词共现：  2/2
```

So the body gate accepts **both** checked records where the title gate accepted one. But that alone is not an upgrade to
`LEVEL B`: a body is thousands of words long and any generic token will appear in it somewhere. The criterion has to be
**context** - the brand word and the manufacturer name inside the same window - which is what
`docs/device/PAPER_CORPUS_REALITY.md` prescribed years of rounds ago ("上下文判据 … 需要全文").

The reference section is removed before judging, because references cite the paper that studied the device and would make
every record look relevant.
"""
from __future__ import annotations

from tools.ops.paper_query import _strip_markup, co_occurs


def test_the_reference_section_is_cut_before_judging():
    xml = ("<article><body><p>The Trilogy valve was implanted in 40 patients.</p></body>"
           "<ref-list><ref>Trilogy valve outcomes, J Cardiol 2021</ref></ref-list></article>")
    body = _strip_markup(xml)
    assert "implanted in 40 patients" in body
    assert "J Cardiol 2021" not in body, "references must not count as device evidence"


def test_a_generic_brand_word_in_a_long_body_does_not_count():
    """The failure mode the co-occurrence rule exists for: `Access` appears in every clinical text."""
    body = ("Patient access was obtained via the right femoral artery. " * 40
            + "The device was deployed without complication.")
    assert co_occurs(body, "Access", "Beckman Coulter") is False


def test_brand_and_manufacturer_in_the_same_window_counts():
    body = ("Methods: the Trilogy transcatheter valve (JenaValve Technology) was used in all cases. "
            "Results: thirty-day mortality was 1.2%.")
    assert co_occurs(body, "Trilogy", "JenaValve") is True


def test_a_company_shorter_than_four_characters_is_not_used():
    """A three-letter company fragment would match almost any window."""
    body = "The Esteem device (Env) was implanted."
    assert co_occurs(body, "Esteem", "Env") is False


def test_an_absent_brand_is_false():
    assert co_occurs("no device named here", "Trilogy", "JenaValve") is False
