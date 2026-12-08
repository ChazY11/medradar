r"""A headline is not a source: the outlet's own figures belong in the grounding text.

Round 481. Measured 2026-12-08 on the MedTech Dive feed: the five items' `summary` fields were **14, 20, 14, 16 and 18
characters** — each one a Chinese translation of its own title. The model was asked to judge a story and handed the
headline back.

The consequence was measured the same day on the top row. The model wrote 「为145亿美元收购」; the guard dropped it as
not-in-source, correctly, because our text had no figure; and the page told the reader
「模型给过一条，但它引用了标题里没有的 145」. The article body (52,323 characters) says

    「agreed to buy Boston Scientific's peripheral embolization coils for $750 million in cash」
    「expected to generate roughly $240 million in revenue this year」

so the fact was true, our text lacked it, and a correct judgement was withheld. Round 480 fixed the currency conversion
(`145亿` == `$14.5 billion`); this fixes the input.

**Two measured constraints on how it is fetched**, both recorded because both cost a round to find:

1. **`urllib` is refused and `curl` is served, with the same User-Agent.** `curl -A "MedRadar/1.0 (+https://medradar.icu;
   research contact@medradar.icu)"` → **200, 205,133 bytes**; `urllib.request` with that same UA and `Accept: text/html`
   → **403**, on Linux and on Windows. So the fetch shells out.
2. **`robots.txt` allows `/news/` and asks for `Crawl-delay: 5`.** The pause is the outlet's stated condition, not a
   nicety, and `_BODY_PAUSE` is that number.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

_SPEC = importlib.util.spec_from_file_location("daily_collect_under_test", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dc)

SOURCE = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")


def test_the_crawl_delay_is_the_one_robots_asks_for():
    """`Crawl-delay: 5` in medtechdive.com/robots.txt, measured 2026-12-08."""
    assert dc._BODY_PAUSE == 5.0


def test_the_fetch_shells_out_because_urllib_is_refused():
    """Measured: curl 200 with our UA, urllib 403 with the same UA. Both on this box and on Windows."""
    body = SOURCE[SOURCE.index("def _body_figures("):]
    body = body[:body.index("\ndef ")]
    assert "subprocess" in body
    assert "curl" in body
    assert "_BODY_UA" in body


def test_it_asks_for_our_identity_not_a_browser():
    """A browser UA would work too and would be a lie about who is reading."""
    assert "MedRadar" in dc._BODY_UA
    assert "Mozilla" not in dc._BODY_UA


def test_only_figure_bearing_sentences_are_kept():
    """Nothing is summarised and nothing paraphrased - the sentences are the article's own."""
    assert dc._FIGURE.search("sells the unit for $750 million in cash")
    assert dc._FIGURE.search("revenue fell 3.5 percent")
    assert dc._FIGURE.search("up to 14.5 billion")
    assert not dc._FIGURE.search("the company said on Monday")


def test_a_failed_fetch_costs_the_empty_string():
    assert dc._body_figures("https://example.test/definitely-not-a-page") == ""


def test_the_news_builder_uses_it_only_when_the_feed_gave_nothing():
    """Guarded by length, so an outlet that ships a real description is not fetched twice."""
    assert "if not _FIGURE.search(summary) and link.startswith" in SOURCE
    assert "_body_figures(link)" in SOURCE


def test_redirects_are_followed():
    """Round 482b. **The feed's links are pre-redirect.**

    Measured 2026-12-08: `/news/jj-launches-monarch-…-/` answers **301** to `…/876523/`, and without `-L` curl returns
    0 bytes — so 9 of the day's 10 articles looked like pages with no figures when they had simply not been followed.
    With `-L` the same five-article sample went **1/5 → 4/5**.
    """
    body = SOURCE[SOURCE.index("def _body_figures("):]
    body = body[:body.index("\ndef ")]
    assert '"-sSL"' in body, "curl must follow the outlet's redirects"
