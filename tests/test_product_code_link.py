"""The fifth identifier shape, and why it is exactly three letters.

Round 229, asking whether the audit's own rule was complete. It checked four shapes - NCT, PMA, 510(k),
patent - and a product code is a first-hand identifier too: its definition, class and regulation live in
FDA's classification database, and `/code?code=NGY` named the code without a way to reach it.

Measured before writing the rule:

    product_code_class   5,181 codes, every one 3 characters, none containing a digit
    openFDA classification API   NGY = "Cannula, Trocar, Ophthalmic" class 1
                                 FPA = "Set, Administration, Intravascular" class 2
    accessdata classification page   400 for this host (the same anti-bot countdown as PMA/510(k))

The first version of the matcher accepted `2 <= len <= 5` and passed `AB`. Two-letter strings are everywhere
on a device page and none of them is a product code; the measured distribution is what made the rule exact.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import _first_party_link, _first_party_url  # noqa: E402


def test_a_three_letter_code_reaches_the_classification_database():
    for code in ("NGY", "FPA", "NKB"):
        url = _first_party_url("product_code", code)
        assert url.endswith("classification.cfm?ID=" + code), url


def test_only_three_letters_count():
    """Measured: 5,181 codes, all three characters, none with a digit."""
    for value in ("AB", "ABCD", "ABCDE", "A1B", "N1", "", "  "):
        assert _first_party_url("product_code", value) == "", value


def test_lowercase_is_accepted_and_uppercased():
    assert _first_party_url("product_code", "ngy").endswith("ID=NGY")


def test_the_code_page_heading_links():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert '_first_party_link("product_code", want)' in source, (
        "the /code page stopped linking the code in its heading")


def test_the_html_carries_the_target_attributes():
    html = _first_party_link("product_code", "NGY")
    assert 'rel="noopener noreferrer"' in html
    assert 'target="_blank"' in html
