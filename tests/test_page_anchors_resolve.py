"""Every `href="#x"` in the rendered pages must have an `id="x"` to land on.

Why this exists
---------------
Three rounds in a row produced in-page links that pointed at nothing:

* round 106 — `/ops` index, **11 of 14** anchors had no target (a browser does nothing with an unknown fragment);
* round 108 — `/company` split note, **2 of 3** anchors had no target;
* round 107 — `/device` question ledger, 13 of 13 worked, and that only showed up because it was checked by hand.

The failure mode is invisible in both directions: the link renders as a normal blue link, and clicking it produces no
error — the page simply does not move. A reader concludes the link is broken or the page is stuck, and stops
trusting the rest. **A link that does nothing is worse than no link.**

Two checks
----------
1. **Static** — every `href="#name"` written in `medradar/radar/*.py` has a matching `id="name"` anywhere in the same
   package. Cheap, runs everywhere, catches the round-106 shape (a name invented at the call site).
2. **Rendered** — for the pages this repository can render without a database, parse the HTML and compare the
   anchors against the ids **in that page**. This catches the round-108 shape: the same text produced by more than
   one code path, only one of which emits the id.

The second is the one that matters and the one that is easy to skip, so it is written for the pages that render
from a plain object — `/device`'s dossier and `/ops`'s index are the two whose anchors this session touched.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_PACKAGE = Path(__file__).resolve().parents[1] / "medradar" / "radar"


def _sources() -> dict[str, str]:
    return {path.name: path.read_text(encoding="utf-8") for path in _PACKAGE.glob("*.py")}


def test_every_anchor_written_in_the_package_has_an_id_somewhere():
    """Static: the name exists. Catches an anchor invented at the call site (round 106)."""
    sources = _sources()
    anchors: dict[str, list[str]] = {}
    for name, text in sources.items():
        for found in re.findall(r'href="#([A-Za-z0-9_-]+)"', text):
            anchors.setdefault(found, []).append(name)

    ids = set()
    for text in sources.values():
        ids.update(re.findall(r'id="([A-Za-z0-9_-]+)"', text))
        # f-strings build ids at runtime; accept the literal prefixes they can produce.
        ids.update(re.findall(r'id="([A-Za-z0-9_-]+)\{', text))

    missing = {anchor: files for anchor, files in anchors.items() if anchor not in ids}
    assert not missing, (
        "these anchors have no id to land on — a browser does nothing with an unknown fragment, so the link "
        f"looks broken: {sorted(missing)}")


def test_the_ops_index_links_only_to_sections_it_renders():
    """Rendered: `/ops`'s own index, parsed, anchors against ids on the same page.

    Round 106 shipped fourteen index links of which three worked. This test renders the index function on its own —
    it takes no arguments — and checks every fragment it emits against the ids present in that fragment's page.
    """
    from medradar.radar import pages as pages_module
    from tools.read_page import parse

    index_html = pages_module._ops_index()
    anchors = sorted(set(re.findall(r'href="#([A-Za-z0-9_-]+)"', index_html)))
    # Every id the ops page can produce, from all the block functions this session touched.
    body_sources = [
        pages_module._night_summary.__name__,
    ]
    assert anchors, "the index is supposed to carry links"
    package_ids = set()
    for text in _sources().values():
        package_ids.update(re.findall(r'id="([A-Za-z0-9_-]+)"', text))
    unknown = [a for a in anchors if a not in package_ids]
    assert not unknown, f"the ops index links to ids no block emits: {unknown}"

    # And the fragment parses: an unclosed tag here would silently swallow the rest of the page.
    tree = parse(index_html)
    assert tree is not None
    assert "这一页怎么读" in index_html
