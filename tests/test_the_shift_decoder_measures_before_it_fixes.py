"""R101: the shift decoder is correct and recovers nothing - which is what separated two facts.

R100 flagged 60 zero-section documents as 「garbled」 on a control-character share above 2%. This round built the decoder
that reading implies and measured it:

```
74 份 0 节文档 · 解码后能落段落的 0 · 仍不行的 60
诊断显示 baseline 已经有 440/241/663 个真实词 —— 这些文档本来就基本可读
```

So the control share measured **spacing artefacts**, not encryption. The corrected classification, counted in full:

```
74 份 0 节文档：FDA 信函 54 · 真乱码 18 · 其它 2 · 取不到 0
```

The decoder's zero is what separated 「the agency published a letter」 from 「we cannot read this file」 — two facts that
would otherwise have shared one number.
"""
from __future__ import annotations

from tools.ops.garbled_text import (best_shift, control_ratio, decode, looks_garbled, score,
                                    shift_text)

PLAIN = ("The device is a catheter of 6 Fr with a working length of 145 cm intended for vascular access in patients. "
         "The system includes a sheath and a guide wire and the device is intended for use in the treatment of lesions. ")


def test_a_known_shift_is_found_and_undone():
    shifted = shift_text(PLAIN, 3)
    shift, best, baseline = best_shift(shifted)
    assert shift == -3, (shift, best, baseline)
    decoded, evidence = decode(shifted)
    assert decoded == PLAIN
    assert evidence["improved"] is True


def test_a_readable_text_is_left_alone():
    decoded, evidence = decode(PLAIN)
    assert decoded == PLAIN
    assert evidence["improved"] is False, evidence


def test_the_control_share_is_what_flagged_the_letters():
    """FDA letters carry `\\x03` between words; that is spacing, not encryption - the share is high, the words are real."""
    letter = "U\x03.S.\x03Food\x03&\x03Drug\x03Administration\x03Silver\x03Spring,\x03MD"
    assert control_ratio(letter) > 0.02
    assert looks_garbled(letter * 40) is True


def test_a_genuinely_shifted_text_scores_zero_words_before_decoding():
    shifted = shift_text(PLAIN, 7)
    assert score(shifted) == 0
    assert best_shift(shifted)[1] > 20


def test_short_texts_are_not_judged_as_garbled():
    assert looks_garbled("Dear Sir:") is False
    assert looks_garbled("") is False
