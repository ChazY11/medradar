r"""A category word is not a company name, and matching one prints another firm's numbers.

Round 520. Measured 2026-12-09 on the live front page, the Moleculin Biotech 8-K row carried:

    关联档案：DUNS 080129843
    档案读数：注册表里名叫 BIOTECH INCORPORATED 的那个法人有 17 台器械 · 1 个产品码

The filing is Moleculin's. The seventeen devices are **BIOTECH INCORPORATED's** — a different registrant whose name
happens to be the second word of Moleculin's. `entity_name` was `BIOTECH`: seven characters that pass the word-boundary
test because 「Biotech」 is a whole word inside 「Moleculin Biotech, Inc.」.

**Queried the register directly**: 21,721 names, and `BIOTECH` is one of them; there is **no** `MOLECULIN` name at all.
So the old code had a wrong answer available and took it, and the right answer was 「this company is not in the register」.

That is the worst error class this product can produce — a true fact about the wrong company, printed beside a true fact
about the right one — and a reader has no way to tell. `_distinctive` requires at least one token of the candidate name
that identifies a company rather than an industry: `MEDTRONIC`, `INSULET`, `BIOCARDIA`, `BIO-RAD` all pass; `BIOTECH`,
`MEDICAL`, `DEVICES`, `HEALTH` cannot stand alone.

Measured with the real register on the same five titles, before and after:

    Moleculin Biotech, Inc. …    BIOTECH 080129843   →  (no link - not in the register)
    BIO-RAD LABORATORIES, INC.   BIO-RAD …          →  BIO-RAD …          unchanged
    INSULET CORP …               INSULET 051334402   →  INSULET 051334402  unchanged
    Medtronic wins FDA approval  MEDTRONIC …        →  MEDTRONIC …        unchanged
    BioCardia files 8-K          BIOCARDIA …        →  BIOCARDIA …        unchanged

One row lost a wrong link; four kept a right one.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

_SPEC = importlib.util.spec_from_file_location("daily_collect_for_names", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dc)

#: A slice of the real register, including the two names that collided.
NAMES = {
    "BIOTECH": "080129843",
    "BIO-RAD LABORATORIES, INC.": "132528295",
    "INSULET": "051334402",
    "MEDTRONIC": "006261481",
    "BIOCARDIA": "877688069",
}


def test_a_generic_word_alone_cannot_match():
    name, duns = dc.link_entity(
        "Moleculin Biotech, Inc. 提交 8-K：Moleculin Expands Annamycin to Pancreatic Cancer Research", NAMES)
    assert (name, duns) == ("", ""), (name, duns)


def test_a_distinctive_name_still_matches():
    for text, expected in (
        ("BIO-RAD LABORATORIES, INC. 提交 8-K", "BIO-RAD LABORATORIES, INC."),
        ("INSULET CORP 提交 8-K：Insulet Appoints Tara Bunch", "INSULET"),
        ("Medtronic wins FDA approval", "MEDTRONIC"),
        ("BioCardia files 8-K", "BIOCARDIA"),
    ):
        name, duns = dc.link_entity(text, NAMES)
        assert name == expected, (text, name, expected)
        assert duns


def test_the_generic_list_covers_what_actually_collided():
    assert "BIOTECH" in dc._GENERIC_NAME_WORDS
    assert "_distinctive" in dir(dc)


def test_a_name_with_one_brand_token_is_distinctive():
    assert dc._distinctive("BIOTECH INCORPORATED") is False
    assert dc._distinctive("MOLECULIN BIOTECH, INC.") is True
    assert dc._distinctive("MEDICAL DEVICES") is False
    assert dc._distinctive("MEDTRONIC") is True


def test_no_link_is_better_than_a_wrong_one():
    """The row that lost its link is the point: an empty block says nothing, a wrong block says something false."""
    name, _ = dc.link_entity("Moleculin Biotech, Inc.", {"BIOTECH": "080129843"})
    assert name == ""


def test_a_short_brand_token_still_passes_the_generic_rule():
    """Round 521. The filter must not have been tightened into uselessness.

    Measured 2026-12-09 against SEC's current 8-K feed and the real 21,721-name register: **100 filings, 3 hit, 97
    blocked** - and the three are Apyx Medical, Insulet and Bio-Rad, all device companies. APYX is four letters and a
    brand, so it passes while BIOTECH does not; that is the distinction the rule is for.
    """
    from medradar.radar import pages  # noqa: F401  (import guard: this test must not need a server)
    assert dc._distinctive("APYX MEDICAL") is True
    assert dc._distinctive("INSULET") is True
    assert dc._distinctive("BIO-RAD LABORATORIES, INC.") is True
    assert dc._distinctive("BIOTECH") is False


def test_a_short_name_is_excluded_by_length_not_by_this_rule():
    """The len(name) < 6 guard predates round 520 and is a different filter.

    Measured while writing this test, wrongly at first: I asserted a four-letter brand would match. It does not, and
    that has nothing to do with _distinctive - link_entity has always skipped names shorter than six characters.
    Keeping the two rules apart matters, because widening this one would not admit short brands either.
    """
    name, duns = dc.link_entity("APIX wins clearance", {"APIX": "123456789"})
    assert (name, duns) == ("", ""), "excluded by length, not by the generic-word rule"
    assert dc._distinctive("APIX") is True, "the brand token itself is fine"
    # And a brand inside a longer registered name does match.
    name, duns = dc.link_entity("APYX Medical Corp files 8-K", {"APYX MEDICAL": "123456789"})
    assert name == "APYX MEDICAL"
