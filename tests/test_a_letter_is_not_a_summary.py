"""R98: a letter stored as 「a document we have」 is worse than no document at all.

Measured 2026-12-12: 95 documents in the library carry **zero sections** (3,114,773 characters), and the two that were
opened are **letters** - `P220013` begins 「Dear Bridget Neumann:」 and describes a post-approval study, `K253508` begins
「Dear Harry Vuong:」. `P{n}B.pdf` / `K{n}.pdf` is whatever the archive holds under that name.

So the fetch path must recognise 「this is not a summary」 and try the other suffix, rather than storing a letter and
letting every downstream count treat the lane as covered.

Both conditions are required: the text must look like a letter **and** contain none of the summary markers. Otherwise a
transmittal letter that mentions `device description` would be discarded, and a short summary that says neither would be
refused for the wrong reason.
"""
from __future__ import annotations

from tools.ops.fda_docs_fetch import looks_like_non_summary

LETTER = "Dear Bridget Neumann:\nThe primary objectives of the PAS will be the following:"
SUMMARY = "Summary of Safety and Effectiveness Data\nDevice Description: the catheter is 6 Fr."
TRANSMITTAL_WITH_CONTENT = "Dear Dr. Smith,\nEnclosed is the 510(k) summary. Device Description: 6 Fr sheath."


def test_a_letter_is_recognised():
    assert looks_like_non_summary(LETTER) == "dear "


def test_a_real_summary_is_not_flagged():
    assert looks_like_non_summary(SUMMARY) is None


def test_a_letter_that_contains_summary_content_is_kept():
    """One condition is not enough: this text is a letter *and* carries a device description."""
    assert looks_like_non_summary(TRANSMITTAL_WITH_CONTENT) is None


def test_empty_text_is_not_judged():
    assert looks_like_non_summary("") is None
    assert looks_like_non_summary("   ") is None


def test_the_marker_set_names_the_letters_that_were_actually_measured():
    from tools.ops.fda_docs_fetch import _NON_SUMMARY, _SUMMARY_MARKERS
    assert "dear " in _NON_SUMMARY and "approval order" in _NON_SUMMARY
    assert "device description" in _SUMMARY_MARKERS
