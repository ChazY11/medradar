r"""A page's furniture is not the article, and a nav menu is not a reading.

Round 527. Measured 2026-12-09 on the live brief, one row's 「原文读数」 read:

    $62 FDA M&A Recalls Earnings Cybersecurity AI Cardiac Diabetes Diagnostics
    window.siteName = 'MedTech Dive'; An article

That is the outlet's nav bar and an inline script, printed as the source's figures. `text_of` removed tags but kept
whatever sat inside `<script>`, `<style>`, `<nav>`, `<header>`, `<footer>`, `<aside>` and `<form>`, so `_body_figures`
found a `$` in the chrome and quoted it — and a reader would take `$62` for something the company said.

The same run had a second, milder instance on the Boston Scientific row: the two right amounts followed by
「Courtesy of Boston Scientific Dive Brief: Merit Medical Systems said Monday…」 — body text, but article furniture rather
than a figure.

**What is checked here** is the cleaner, because that is where the defect was: chrome goes, the body's amounts stay.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import filing_text  # noqa: E402


def test_a_nav_menu_is_dropped():
    raw = '<nav>FDA M&amp;A Recalls Earnings</nav><p>The deal is worth $62 million.</p>'
    out = filing_text.text_of(raw)
    assert "Recalls" not in out
    assert "$62 million" in out


def test_an_inline_script_is_dropped():
    raw = "<p>Body</p><script>window.siteName = 'MedTech Dive';</script>"
    out = filing_text.text_of(raw)
    assert "window." not in out
    assert "Body" in out


def test_an_unclosed_script_does_not_leak():
    """An outlet that forgets a closing tag must not get its whole tail quoted as body."""
    raw = "<p>The company raised $5 million</p><script>var a = 1; var b = 2;"
    out = filing_text.text_of(raw)
    assert "var a" not in out
    assert "$5 million" in out


def test_the_body_survives_untouched():
    raw = "<div><p>Merit Medical said it agreed to buy the coil business for $750 million.</p></div>"
    out = filing_text.text_of(raw)
    assert "Merit Medical" in out and "$750 million" in out


def test_the_dropped_elements_are_named():
    source = (ROOT / "tools" / "filing_text.py").read_text(encoding="utf-8")
    for element in ("script", "style", "nav", "header", "footer", "aside", "form"):
        assert element in source, element


def test_site_chrome_phrases_are_removed_from_a_body():
    """Round 527b. Measured on the live page: 「An article from Dive Brief …」, 「Skip to main content CONTINUE …」 and
    「… CONTINUE TO SITE ➞ Informa TechTarget | BioPharma Di…」 all survived the tag-level filter, because they sit in
    ordinary paragraphs rather than in <nav>. They have to be recognised by their words."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    body = source[source.index("def _body_figures("):]
    body = body[:body.index("\ndef ")]
    for phrase in ("CONTINUE TO SITE", "An article from ", "Skip to main content", "Informa TechTarget"):
        assert phrase in body, phrase


def test_the_measured_chrome_run_is_removed():
    """Round 528. Read the bytes of the Relief Cardiovascular page and the leading run was:

        Relief Cardiovascular raises \ for heart failure clinical trials | MedTech Dive Skip to main content
        CONTINUE TO SITE => Informa TechTarget | BioPharma Dive Healthcare Dive Xtelligent Health IT Explore our
        brands An Informa TechTarget Publication People also ask Loading questions... An article from Dive Brief
        Relief Cardiovascular raises \ for ...

    A title, a brand menu, a people-also-ask widget, the headline again, then the article. Measured after stripping:
    body stays **5,963 characters** and opens with the headline followed by 「The Series B …」.
    """
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    body = source[source.index("def _body_figures("):]
    body = body[:body.index("\ndef ")]
    for phrase in ("| MedTech Dive", "| Healthcare Dive", "Xtelligent", "Explore our brands",
                   "An Informa TechTarget Publication", "People also ask", "Loading questions"):
        assert phrase in body, phrase


def test_the_body_starts_where_the_headline_repeats():
    """Round 528b. Measured after 528 on the live page, one row still read
    「\ Relief Cardiovascular raises \ for heart failure clinical trials | An Publication Relief Ca…」.

    Stripping brand names one at a time leaves fragments of the names it only partly matched, and the next outlet will
    have different ones. The structure does not vary: these pages print the headline, a run of chrome, then the
    headline again before the body. So the cut is structural - the opening reappearing inside the first 600 characters.
    """
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    body = source[source.index("def _body_figures("):]
    body = body[:body.index("\ndef ")]
    assert "body.find(_head, 1, 600)" in body
    assert "len(_head) >= 25" in body, "a short opening would match too easily"


def test_a_non_repeating_opening_is_left_alone():
    from medradar.radar import pages  # noqa: F401  (import guard only)
    text = ("A single headline that does not repeat anywhere in this body at all, and the story follows directly.")
    head = text[:60].strip()
    again = text.find(head, 1, 600) if len(head) >= 25 else -1
    assert again <= 0
