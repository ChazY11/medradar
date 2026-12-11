"""Two different reasons a document yields no sections - and they must not share a number.

R101 measured the 74 sectionless documents and found **54 FDA letters** and **18 genuinely garbled files**. A letter is a
publication fact (the agency released a letter, not a summary); a garbled file is a readability fact. Counting them
together made 「we cannot read this」 look like 「the source has nothing」.

This module names each case from evidence in the text, so the fetch path can record `letter` or `garbled_encoding` instead
of a bare `extracted` with zero sections.
"""
from __future__ import annotations

import unicodedata

#: FDA letterhead. An approval/transmittal letter carries the agency address block; a summary does not.
LETTERHEAD = ("food & drug administration", "new hampshire avenue", "silver spring, md",
              "10903 new hampshire")

#: A letter that happens to state the device's indications is still a letter - the marker is the letterhead, not the word.
LETTER = "letter"
GARBLED = "garbled_encoding"


def control_ratio(text: str) -> float:
    if not text:
        return 0.0
    return sum(1 for char in text if unicodedata.category(char) in ("Cc", "Co", "Cn")) / len(text)


def letters_only_ratio(text: str) -> float:
    """Share of alphabetic characters. Garbled extraction replaces letters, so this collapses."""
    if not text:
        return 0.0
    return sum(1 for char in text if char.isalpha()) / len(text)


def classify_unreadable(text: str) -> str | None:
    """`letter` / `garbled_encoding` / None, from the text alone.

    Order matters: a letterhead is a positive identification, so it wins over the garbled heuristic - an FDA letter often
    contains `\\x03` between words, which would otherwise read as garbling.
    """
    if not text or len(text) < 200:
        return None
    head = text[:6000].lower()
    if any(marker in head for marker in LETTERHEAD):
        return LETTER
    # 乱码的判据是「控制字符很多 **且** 字母很少」。只看控制字符会把信误判（信里也有大量 `\x03` 空白）。
    if control_ratio(text) > 0.02 and letters_only_ratio(text) < 0.55:
        return GARBLED
    return None
