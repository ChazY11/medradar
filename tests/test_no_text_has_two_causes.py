"""R80: 「no text」 has two different causes, and only one of them is the document's fault.

R79 measured download 15/15 but extraction 10/15. Calling all five 「scanned」 would be wrong; the two causes need
different work (OCR vs. a better parser). The discriminator is two object counts in the raw PDF:

```
字体对象 (/Font)   图片对象 (/Subtype /Image)   结论
>0               ≈0                        有文字却读不出 -> extractor-gap（改解析器）
≈0               >0                        纯图像页      -> scanned（要 OCR）
≈0               ≈0                        结构空        -> blank
```

Measured on production 2026-12-11 (`text_state='empty'`, all `reason=no_content_stream`):

```
P000006  images=15 fonts=0   -> scanned
P010015  images=43 fonts=3   -> scanned
P010031  images=55 fonts=3   -> scanned
P010032  images=0  fonts=43  -> extractor-gap    <- 43 font objects, zero parseable content streams
P010033  images=0  fonts=62  -> extractor-gap
```

So **3 need OCR and 2 are my own parser's blind spot** (PDF 1.5+ object streams). `--write` records
`needs_ocr` / `needs_extractor` so downstream cannot treat them as 「collected, done」.
"""
from __future__ import annotations

from tools.ops.pdf_extract_diagnose import (BLANK, EXTRACTOR_GAP, SCANNED, STATE_OF,
                                            classify)


def test_text_present_is_extracted():
    assert classify(text_chars=37000, fonts=12, images=0, reason=None) == "extracted"


def test_fonts_without_images_is_an_extractor_gap():
    """P010032/P010033: 43 and 62 font objects, no images, zero parseable streams."""
    assert classify(text_chars=0, fonts=43, images=0, reason="no_content_stream") == EXTRACTOR_GAP


def test_images_without_fonts_is_a_scan():
    """P000006: 15 images, no font objects at all."""
    assert classify(text_chars=0, fonts=0, images=15, reason="no_content_stream") == SCANNED


def test_images_with_a_few_fonts_is_still_a_scan():
    """P010015/P010031 carry 3 font objects (a header stamp) but 43/55 images - mostly scanned."""
    assert classify(text_chars=0, fonts=3, images=43, reason="no_content_stream") == SCANNED


def test_nothing_at_all_is_blank():
    assert classify(text_chars=0, fonts=0, images=0, reason=None) == BLANK


def test_each_verdict_maps_to_a_distinct_state():
    states = {STATE_OF[SCANNED], STATE_OF[EXTRACTOR_GAP], STATE_OF[BLANK]}
    assert len(states) == 3, states
    assert STATE_OF[SCANNED] == "needs_ocr"
    assert STATE_OF[EXTRACTOR_GAP] == "needs_extractor"
