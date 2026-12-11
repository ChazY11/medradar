"""R81: my R80 diagnosis was wrong - it was line endings, not object streams.

R80 said two failed documents were 「PDF 1.5+ object streams」. Measured properly this round on the real files:

```
P010032  /ObjStm  0    /XRef 0   /FlateDecode 35   /ASCII85Decode 18   纯 CR 行尾
P010033  /ObjStm  0    /XRef 0   /FlateDecode 22                         纯 CR 行尾
```

**No object streams exist in either file.** The extractor's own note said it: `stream without endstream`. The cause is
that both PDFs use **CR-only** line endings (Mac-era), and `_STREAM_RE`/`_ENDSTREAM_RE` required `\r?\n` — so no stream
was ever found, and the loop `break`t on the first miss. One bad stream zeroed the whole document.

So the fix is two lines of tolerance plus not aborting the scan, and the acceptance test is text out of a CR-only PDF.
"""
from __future__ import annotations

import zlib

from medradar.radar.pdf import extract_text

CONTENT = b"BT /F1 12 Tf 72 720 Td (Hello world from fixture, text layer present) Tj ET"


def _pdf(eol: bytes) -> bytes:
    stream = zlib.compress(CONTENT)
    return (b"%PDF-1.4" + eol + b"1 0 obj" + eol
            + b"<< /Length " + str(len(stream)).encode() + b" /Filter /FlateDecode >>" + eol
            + b"stream" + eol + stream + eol + b"endstream" + eol + b"endobj" + eol + b"%%EOF" + eol)


def test_cr_only_line_endings_are_read():
    """P010032 / P010033: Mac-era CR line endings made every stream invisible."""
    result = extract_text(_pdf(b"\r"))
    assert result.text.strip(), result.reason
    assert "Hello world from fixture" in result.text


def test_lf_and_crlf_still_work():
    for eol in (b"\n", b"\r\n"):
        result = extract_text(_pdf(eol))
        assert "Hello world from fixture" in result.text, (eol, result.reason)


def test_one_broken_stream_does_not_zero_the_document():
    """A `stream` without `endstream` used to `break` the scan: every later stream was ignored."""
    good = _pdf(b"\r")
    broken_then_good = good.replace(b"stream\r", b"stream\r", 1)
    # inject a dangling "stream" marker early, with no endstream until the real one
    sabotaged = broken_then_good.replace(b"%PDF-1.4\r", b"%PDF-1.4\rstream\r", 1)
    result = extract_text(sabotaged)
    assert "Hello world from fixture" in result.text, result.reason


def test_a_scan_with_no_text_operators_is_still_reported_honestly():
    result = extract_text(b"%PDF-1.4\n1 0 obj\n<< >>\nstream\nq 1 0 0 1 0 0 cm /Im0 Do Q\nendstream\nendobj\n%%EOF\n")
    assert result.char_count == 0
    assert result.has_text_layer is False
    assert result.reason in ("no_content_stream", "no_text_operators")
