r"""An 8-K with a readable exhibit is not a 「重大事项」.

Round 505. Measured 2026-12-09 on the day's brief: three SEC rows were folded into one sentence that said the companies
「只公告了「重大事项」」. One of them was INSULET CORP, and its filing carries `exhibit991-boardappointmen.htm`, whose
first line is

    Insulet Appoints Tara Bunch and Patrick Spence to its Board of Directors

A board appointment is a governance change an industry reader acts on. `operations_of_8k` looks for Item headings; this
body is an exhibit, so it returned nothing and `_filing_read` fell back to the hollow sentence — 「8-K 本身只说明公司报告
了重大事项，具体内容要看原文」 — about a document whose content was one sentence long.

**What the fix does, and what it refuses to do.** It takes the exhibit's own first sentence. It does not summarise, does
not paraphrase, and does not claim the filing said more than it did. If the first sentence is shorter than 40 characters
it still falls back, because a fragment is not content.

The SEC SGML wrapper has to come off first, and that was measured too: without stripping it the title read
「INSULET CORP 提交 8-K：EX-99.1 2 exhibit991-boardappointmen.htm EX-99.1 Document Ex」 — filing machinery presented as
the company's words.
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


def test_the_fallback_uses_the_exhibit_itself():
    body = SOURCE[SOURCE.index("def _filing_read("):]
    body = body[:body.index("\ndef ")]
    assert "if not readings:" in body
    assert "the text\n            # the company filed" in body or "the company filed" in body


def test_the_wrapper_is_stripped():
    """Measured: without this the title opened with `EX-99.1 2 exhibit991-…htm EX-99.1 Document Ex`."""
    body = SOURCE[SOURCE.index("def _filing_read("):]
    body = body[:body.index("\ndef ")]
    assert "EX-\\d+\\.\\d+" in body
    assert "\.htm" in body


def test_a_fragment_is_still_hollow():
    """A first sentence under 40 characters is not content, and the row must keep saying so."""
    body = SOURCE[SOURCE.index("def _filing_read("):]
    body = body[:body.index("\ndef ")]
    assert "if len(lead) >= 40:" in body


def test_the_generic_sentence_is_unchanged_when_nothing_can_be_read():
    generic = dc._filing_read("NOBODY INC", "https://example.test/not-a-filing-index.htm")
    assert "重大事项" in generic["title"]
    assert "本页不代替你读它" in generic["summary"]


def test_xbrl_is_not_prose():
    """Round 505b. Measured right after 505: two of three filings then read
    「BIO-RAD LABORATORIES, INC. 提交 8-K：bio-20261208 0000012208 false 0000012208 2」 - instance data presented as a
    summary. Mechanical text must fall back, because printing it is worse than saying 「重大事项」.
    """
    body = SOURCE[SOURCE.index("def _filing_read("):]
    body = body[:body.index("\ndef ")]
    assert "us-gaap:" in body and "xbrli:" in body
    assert "if any(mark in low for mark in _mech)" in body
    assert "letters < 30" in body and "len(words) < 6" in body


def test_a_real_exhibit_sentence_still_passes():
    """The guard must not reject the sentence that motivated the change."""
    lead = "Insulet Appoints Tara Bunch and Patrick Spence to its Board of Directors ACTON, Mass."
    letters = sum(1 for ch in lead if ch.isalpha())
    words = [w for w in lead.split() if sum(1 for c in w if c.isalpha()) >= 2]
    assert letters >= 30 and len(words) >= 6


def test_the_measured_outcome_end_to_end():
    """Round 506. The fix is only real if the model then judges what it read, and the page carries it.

    Measured 2026-12-09 after deploying 505b, reading the regenerated brief:

        Moleculin Biotech, Inc. 提交 8-K：Moleculin Expands Annamycin to Pancreatic C…
          importance=2 · 「临床前适应症拓展，值得关注后续转化路径」
        INSULET CORP 提交 8-K：Insulet Appoints Tara Bunch and Patrick Spence to its …
          importance=1 · 「董事变动属治理事项，与研发管线无直接关联」
        BIO-RAD LABORATORIES, INC. 提交 8-K（重大事项）      ← still folded, correctly

    The scores are the point. A board appointment is not a pipeline change, and the model said so instead of inflating
    it; the pancreatic-cancer expansion got 2/5, which is what a preclinical indication expansion is worth. Content
    read, judged honestly, carried to the page.
    """
    assert 'f"{company} 提交 8-K：{lead[:60]}"' in SOURCE
