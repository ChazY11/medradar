"""Some 510(k) summaries contain a stretch of text shifted by a constant, and it is reversible.

Why this file exists
--------------------
Measured 2026-12-10 on `/device?query=K263827` (FARA DRIVE+ Steerable Sheath):

    这份文件有正文（下面给了字数），但我们没能把它分成章节——卡在我们的分段器，不是原文没有内容。
    ... PDF 字体编码错乱。                                  sections_present_but_not_split

That sentence was half right. The text after the FDA cover letter reads:

    )$5$'5,9(                        → FARA DRIVE
    6WHHUDEOH 6KHDWK                 → Steerable Sheath
    %RVWRQ 6FLHQWLILF &RUSRUDWLRQ    → Boston Scientific Corporation

Every letter is exactly **+29** in ASCII. `6`(0x36)+29 = `S`(0x53); `W`(0x77)... `W`+29 is `t`; the pattern holds
for the whole block. It is a Caesar shift over the 95 printable characters, produced by a font whose ToUnicode
map is wrong — a property of the PDF, not of our parser.

So the answer to 「这个产品是什么」 was sitting in the file:

    The FARADRIVE Steerable Sheath is used to facilitate access to the vasculature and into the chambers of the
    heart. The handle is furnished with a rotating Actuator Knob that enables a single plane unidirectional
    deflection...

    Intended Use: percutaneous catheter introduction into the vasculature and into the chambers of the heart,
    including the left side of the heart through the interatrial septum.

What is recovered and what is not
---------------------------------
**Letters, spaces and punctuation are recovered** because the shift is uniform across the printable range.

**Digits are not, and this is not a bug in this module.** In these documents the digits are drawn with a
different font whose mapping is lost, not shifted — `CFR Part 870.1280` decodes as `CFR Part`, `K263827` decodes
as `K`, `8 pages` decodes as `8`. A reader must be told that, because a decoded sentence with a missing number
reads as a sentence with no number in it.

Nothing here guesses at a number, a model name or a date. The block is shifted or it is not; when the shift test
does not fire, the text is returned untouched.
"""

from __future__ import annotations

#: The shift measured on the K263827 summary. Every letter in the block moved by this many printable positions.
SHIFT = 29

#: PDF writers use these where a space belongs. `\x03` and `\x07` are spaces and tabs in these files; `\x0c` is a
#: page break and must survive as a newline or the paragraph structure is lost.
_CONTROL_SPACES = ("\x03", "\x07")
_CONTROL_NEWLINES = ("\x0c", "\x0b")

#: Below this share of control-space characters the block is ordinary text and must not be touched.
_MIN_CONTROL_DENSITY = 0.02
#: A shifted block is at least this long before it is worth trying.
_MIN_BLOCK = 400


def _shift_chars(text: str) -> str:
    out = []
    for ch in text:
        code = ord(ch)
        if code < 0x20:
            if ch in _CONTROL_SPACES:
                out.append(" ")
            elif ch in _CONTROL_NEWLINES:
                out.append("\n")
            else:
                out.append(ch)
        else:
            out.append(chr(0x20 + (code - 0x20 + SHIFT) % 95))
    return "".join(out)


def looks_shifted(text: str) -> bool:
    """True when a block's control-space density says it came through the broken font.

    Ordinary English prose has essentially none of these characters. A block written by the broken font has one
    between nearly every word, because the space glyph is mapped to `\\x03` alongside the letters being shifted.
    """
    if len(text) < _MIN_BLOCK:
        return False
    letters = sum(1 for ch in text if ch.isascii() and ch.isprintable())
    if not letters:
        return False
    control = sum(1 for ch in text if ch in _CONTROL_SPACES)
    return (control / letters) >= _MIN_CONTROL_DENSITY


def decode_block(text: str) -> str:
    """Recover a shifted block. Returns the input unchanged when it does not look shifted."""
    if not looks_shifted(text):
        return text
    return _shift_chars(text)


def decode_document(text: str) -> tuple[str, bool]:
    """Decode the shifted stretch of a 510(k) summary, keeping the readable cover letter as it is.

    The FDA cover letter at the top is ordinary text; the manufacturer's summary after `Enclosure` is the part
    that comes through the broken font. Splitting on that marker keeps the letter readable and recovers the
    summary, which is where the device description lives.

    Returns `(text, decoded)` so a caller can say on the page whether anything was recovered.
    """
    if not text:
        return text, False
    marker = "Enclosure"
    index = text.find(marker)
    if index < 0:
        # No cover letter: the whole document may still be shifted.
        if looks_shifted(text):
            return _shift_chars(text), True
        return text, False
    head, tail = text[:index + len(marker)], text[index + len(marker):]
    if not looks_shifted(tail):
        return text, False
    return head + "\n" + _shift_chars(tail), True
