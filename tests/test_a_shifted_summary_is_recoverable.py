"""Round 625: 有些 510(k) Summary 的正文整体移了一个固定量，而它是可逆的。

实测 2026-12-10 在 `/device?query=K263827`（FARA DRIVE+ Steerable Sheath）上，页面说：

    这份文件有正文（下面给了字数），但我们没能把它分成章节——卡在我们的分段器，不是原文没有内容。
    ... PDF 字体编码错乱。                                  sections_present_but_not_split

那句话对了一半。`Enclosure` 之后的正文是：

    )$5$'5,9(                        → FARA DRIVE
    6WHHUDEOH 6KHDWK                 → Steerable Sheath
    %RVWRQ 6FLHQWLILF &RUSRUDWLRQ    → Boston Scientific Corporation

每个字母正好 **+29**（`6`+29=`S`，`W`+29=`t`，`H`+29=`e`）。是打印字体 ToUnicode 映射错造成的
Caesar 移位，可逆。所以「这个产品是什么、怎么工作的」的答案一直在文件里：

    The FARADRIVE Steerable Sheath is used to facilitate access to the vasculature and into the chambers
    of the heart. The handle is furnished with a rotating Actuator Knob that enables a single plane
    unidirectional deflection...

    Intended Use: percutaneous catheter introduction into the vasculature and into the chambers of the
    heart, including the left side of the heart through the interatrial septum.

**恢复的是字母、空格与标点；恢复不了的是数字**——那些数字用的是另一套字体，映射是丢失而不是移位。
`CFR Part 870.1280` 解出来是 `CFR Part`，`K263827` 是 `K`。所以解码过的句子必须被标注，否则读者会把
「没有数字」读成「这句话本来就没有数字」。
"""

import pytest

from medradar.radar.documents import split_sections
from medradar.radar.pdf_shift import SHIFT, decode_block, decode_document, looks_shifted

PLAIN = ("The FARADRIVE Steerable Sheath is used to facilitate access to the vasculature and into the "
         "chambers of the heart. The handle is furnished with a rotating Actuator Knob.")


def _broken(text: str) -> str:
    """Reproduce what the broken font produces: letters shifted, spaces as \\x03."""
    out = []
    for ch in text:
        if ch == " ":
            out.append("\x03")
        elif ch.isprintable():
            out.append(chr(0x20 + (ord(ch) - 0x20 - SHIFT) % 95))
        else:
            out.append(ch)
    return "".join(out)


def test_the_shift_is_detected_and_undone():
    broken = _broken(PLAIN * 12)
    assert looks_shifted(broken)
    assert decode_block(broken).replace(" ", "") == (PLAIN * 12).replace(" ", "")


def test_ordinary_prose_is_never_touched():
    """The test must not fire on a document that is already readable."""
    assert not looks_shifted(PLAIN * 12)
    assert decode_block(PLAIN * 12) == PLAIN * 12


def test_a_short_block_is_left_alone():
    """Below the length floor there is not enough evidence; guessing would corrupt a fine document."""
    assert not looks_shifted(_broken("short"))


def test_the_cover_letter_stays_readable_and_the_summary_is_recovered():
    doc = "U.S. Food & Drug Administration\nRe: K263827\nLetter body\nEnclosure\n" + _broken(PLAIN * 8)
    recovered, decoded = decode_document(doc)
    assert decoded
    assert "U.S. Food & Drug Administration" in recovered, "the cover letter is ordinary text"
    assert "FARADRIVE Steerable Sheath" in recovered


def test_splitting_finds_the_device_description_only_after_decoding():
    """The whole point: the sections exist, the splitter could not see them through the shift."""
    body = ("Device Description\n"
            + PLAIN + "\n"
            "Intended Use\n"
            "The FARADRIVE Steerable Sheath is intended for percutaneous catheter introduction into the "
            "vasculature and into the chambers of the heart.\n"
            # The real shifted stretch is ~10,000 characters; the detector's length floor is 400, so a short
            # fixture would test the floor rather than the decoder.
            + "Predicate Comparison\n" + PLAIN + "\n")
    doc = "U.S. Food and Drug Administration\nEnclosure\n" + _broken(body)

    before = set(split_sections(doc))
    recovered, decoded = decode_document(doc)
    assert decoded
    after = set(split_sections(recovered))
    assert "device_description" in after
    assert "intended_use" in after
    assert after > before, "decoding must reveal sections that were not visible before"


def test_the_decoder_never_manufactures_a_digit():
    """A lost number must stay lost.

    In the real files the digits were drawn with a **different** font whose mapping is gone, not shifted — so
    `CFR Part 870.1280` decodes as `CFR Part`. This module shifts printable characters uniformly and therefore
    cannot create a digit out of a letter: the only digits it can emit are digits that were already there.

    The assertion is containment, not absence: a fixture built by shifting a string that *contains* digits will
    bring those same digits back, and that is correct behaviour. What must never happen is a digit appearing
    that the input did not have.
    """
    body = "CFR Part 8701280 Product Code DRA Device Description\n" + (PLAIN + "\n") * 4
    plain_digits = {c for c in body if c.isdigit()}
    recovered, decoded = decode_document("cover\nEnclosure\n" + _broken(body))
    assert decoded
    recovered_digits = {c for c in recovered if c.isdigit()}
    assert recovered_digits == plain_digits, "the digit set must be exactly what the input carried"
