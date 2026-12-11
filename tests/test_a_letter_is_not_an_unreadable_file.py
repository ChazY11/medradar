"""R102: a letter and an unreadable file must not share a count.

R101 measured the sectionless documents: **54 FDA letters, 18 genuinely garbled**. Both were stored as `extracted` with
zero sections, so every report summed them and 「the agency published a letter」 looked like 「we cannot read this」.

Measured after recording the states and re-fetching:

```
before:  extracted 377 · no_summary 1 · needs_ocr 1
after:   extracted 319 · letter 53 · garbled_encoding 5 · no_summary 1 · needs_ocr 1
0 节文档：letter 53 · extracted 14 · garbled_encoding 5 · no_summary 1 · needs_ocr 1
```
"""
from __future__ import annotations

from tools.ops.not_a_summary import GARBLED, LETTER, classify_unreadable, control_ratio, letters_only_ratio

LETTERHEAD = ("U.S. Food & Drug Administration\n10903 New Hampshire Avenue\nSilver Spring, MD 20993\n"
              "Dear Dr. Smith,\nIndications for use are enclosed for your review.\n") * 5
GARBLED_TEXT = "\x03 \x03 \x03 \x03 " * 400
READABLE = ("The device is a catheter of 6 Fr with a working length of 145 cm, intended for vascular access. " * 6)


def test_a_letterhead_is_positive_identification():
    assert classify_unreadable(LETTERHEAD) == LETTER


def test_a_letter_mentioning_summary_words_is_still_a_letter():
    """The letterhead is the marker, not the word 「indications」 - otherwise 53 real letters read as summaries."""
    assert "indications" in LETTERHEAD.lower()
    assert classify_unreadable(LETTERHEAD) == LETTER


def test_control_characters_replacing_letters_is_garbling():
    assert control_ratio(GARBLED_TEXT) > 0.02
    assert letters_only_ratio(GARBLED_TEXT) < 0.55
    assert classify_unreadable(GARBLED_TEXT) == GARBLED


def test_a_readable_document_is_not_classified():
    assert classify_unreadable(READABLE) is None


def test_short_text_is_never_classified():
    assert classify_unreadable("Dear Sir:") is None
    assert classify_unreadable("") is None
