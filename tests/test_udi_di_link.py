"""A DI is what AccessGUDID keys on, and its shape is wider than it looks.

Round 231, checking for a sixth identifier shape. The answer was yes for DI and no for the other two:

    DI      accessgudid.nlm.nih.gov/devices/07615208305968   200, 50 KB, titled
            "AccessGUDID - DEVICE: Resin Teeth / DCL / PE (07615208305968)"     usable
    DUNS    dnb.com                                          403                 not usable
    GMDN    gmdnagency.org                                   200, but the terms need a paid licence

`/device` already printed the DI - `08500835120017` appeared on the page - as plain text. It is now a link.

**The bound is loose on purpose, and the reason is measured.** From the register:

    14 characters   4,724,332     (GS1)
    13 characters     122,418
    11 characters     101,065
    12 characters      85,756
    15 characters      56,636
    16 characters      38,937
    10 characters      32,076
    17 characters      31,750
    non-digit present 609,156     = 11.6% of 5,258,159

So `len == 14 and isdigit()` - the obvious rule - would silently skip **one DI in nine**, because HIBCC and
ICCBBA issue alphanumeric DIs. The rule accepts 10-20 alphanumerics instead, and that is only safe because
it is called at the one place that already knows the string is a DI. A shape this loose must not be applied
to arbitrary page text, and the docstring says so.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import _first_party_link, _first_party_url  # noqa: E402


def test_a_real_di_reaches_accessgudid():
    assert _first_party_url("udi_di", "07615208305968") == \
        "https://accessgudid.nlm.nih.gov/devices/07615208305968"
    assert _first_party_url("udi_di", "08500835120017") == \
        "https://accessgudid.nlm.nih.gov/devices/08500835120017"


def test_an_alphanumeric_di_is_not_skipped():
    """11.6% of the register's DIs carry a non-digit; a digits-only rule would drop one in nine."""
    assert _first_party_url("udi_di", "HIBCC1234567890").endswith("/HIBCC1234567890")
    assert _first_party_url("udi_di", "A1B2C3D4E5").endswith("/A1B2C3D4E5")


def test_a_di_with_a_gs1_application_identifier_is_not_linked():
    """We store the bare DI; `(01)` is a carrier prefix, and AccessGUDID would not find it."""
    assert _first_party_url("udi_di", "(01)00643169002146") == ""


def test_short_and_overlong_strings_are_left_alone():
    for value in ("SHORT", "ABCDEF", "", "  ", "X" * 25):
        assert _first_party_url("udi_di", value) == "", value


def test_the_device_page_renders_both_di_sites_as_links():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert source.count('_first_party_link("udi_di"') >= 2 or \
        source.count("_first_party_link('udi_di'") >= 1, (
        "the device page's DI chip or table stopped linking")
    assert '_first_party_link("udi_di", ref.di) or "—"' in source


def test_the_html_is_a_new_tab_link():
    html = _first_party_link("udi_di", "07615208305968")
    assert 'target="_blank"' in html and 'rel="noopener noreferrer"' in html
