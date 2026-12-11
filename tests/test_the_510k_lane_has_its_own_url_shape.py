"""R90: the 510(k) lane was empty, and that is what most 「absent」 really meant.

Measured on production 2026-12-12:

```
absent 195 = 无归档 152（其中 K 号 150 · P 号 2）+ 有归档零值 43 + 积压 0
库内 510k_summary 文档：1
K 摘要 URL 探测：pdf26/K263850.pdf 206 · K262499.pdf 206 · K261104.pdf 206
补采 24 份 -> 510k_summary 1 -> 25 · sections 238 -> 312
```

`技术参数 absent` mixed two meanings: 「this device's sections contain no values」 and 「we never collected this class of
submission」. The second was 150 of 195 — three quarters of the apparent 「no data」 was an empty lane, and the fix is a URL
template rather than a new extractor.
"""
from __future__ import annotations

from tools.ops.fda_docs_gap import candidates


def test_a_pma_tries_the_three_directory_forms_with_b_a_c_suffixes():
    urls = candidates("P010033")
    assert any(u.endswith("pdf01/P010033B.pdf") for u in urls), urls[:3]
    assert any(u.endswith("pdf1/P010033B.pdf") for u in urls), urls[:6]
    assert any("/pdf/P010033B.pdf" in u for u in urls), urls[:9]


def test_a_510k_tries_the_same_directories_without_a_letter_suffix():
    urls = candidates("K263850")
    assert any(u.endswith("pdf26/K263850.pdf") for u in urls), urls
    assert not any(u.endswith(("B.pdf", "C.pdf", "A.pdf")) for u in urls), urls


def test_the_five_character_and_unknown_forms_yield_nothing():
    assert candidates("K12345") == []
    assert candidates("M123456") == []
    assert candidates("") == []


def test_both_families_iterate_the_three_measured_directories():
    """`pdf{yy}`, `pdf{last digit}` and `pdf` were all observed in production - for both families.

    PMA multiplies them by three suffixes (B/C/A), 510(k) by one, so the totals differ by design: 9 and 3.
    Asserting one count for both would have been a test about the wrong subject.
    """
    assert len(candidates("P130008")) == 9
    assert len(candidates("K254094")) == 3
    for number in ("P130008", "K254094"):
        directories = {url.split("/cdrh_docs/")[1].split("/")[0] for url in candidates(number)}
        assert len(directories) == 3, (number, directories)
