"""`("/", "510k")` excused every page on the site, because `/` is a prefix of all of them.

Round 303, fixing a defect I introduced in round 302. The cap was the right idea and the wrong fix: it bounded
how much an over-broad pattern could hide, not how wide the pattern was.

    "/".startswith("/")                        True
    "/company?q=medtronic".startswith("/")     True      <- nobody wrote an excuse for this page
    "/device?query=K1".startswith("/")         True

The first run of the capped version excused `/company?q=medtronic`, which is how this was found - by a test that
asked for a page nobody had ever exempted.

**The fragment now says whether it is a prefix.** `/device*` matches by prefix on purpose (any query); `/` and
`/lineage` must match the page exactly. Two mechanisms, one rule each:

* the **match** decides which pages an entry may speak about,
* the **cap** decides how many identifiers it may cover on such a page.

Round 302 shipped the cap without the first. A reader of the old code could not tell `/device` meant "any device
page" while `/` meant "the landing page" - the two were written in the same syntax for two different meanings,
which is why the mistake was easy to make and easy to miss.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import first_party_audit  # noqa: E402


def _excused(page: str, bare: int) -> set[str]:
    return first_party_audit._excused(page, {"510k": {"linked": 0, "bare": bare}})


def test_the_root_page_excuse_does_not_reach_other_pages():
    """`/` used to match everything by prefix. Pages under no fragment at all must not be excused."""
    assert _excused("/company?q=medtronic", 1) == set()
    assert _excused("/trials?q=x", 1) == set()
    assert _excused("/sources", 1) == set()
    # `/device?query=…` IS covered - by its own entry, not by `/`. Saying so here keeps the two apart.
    assert _excused("/device?query=K213506", 1) == {"510k"}


def test_the_root_page_excuse_still_covers_the_root_page():
    assert _excused("/", 1) == {"510k"}


def test_the_device_prefix_still_reaches_device_pages():
    """`/device*` is a prefix on purpose: any query is the same page."""
    assert _excused("/device?query=infusion", 1) == {"510k"}
    assert _excused("/device?query=K213506", 2) == {"510k"}


def test_the_device_prefix_does_not_reach_a_lookalike_path():
    assert _excused("/devicex", 1) == set()


def test_a_table_above_the_cap_is_still_reported():
    assert _excused("/device?query=K213506", 20) == set()


def test_lineage_is_exact():
    assert _excused("/lineage", 1) == {"510k"}
    assert _excused("/lineage?q=K1", 1) == set()


def test_every_fragment_is_explicit_about_being_a_prefix():
    """A reader must be able to tell "any device page" from "the landing page"."""
    for fragment, _shape in first_party_audit.EXCUSED:
        assert fragment.endswith("*") or "?" not in fragment, fragment
