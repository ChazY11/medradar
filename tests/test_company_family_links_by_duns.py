"""A name is not an identity, so the "other entities" list must link by DUNS.

Round 217. The family block on `/company` carried this:

    if duns:
        # Same name, different DUNS: link by DUNS so the reader lands on that exact entity ...
        head = f'<a href="/company?q={quote(name)}">{esc(name)}</a>'
    else:
        head = f'<a href="/company?q={quote(name)}">{esc(name)}</a>'

The comment described a fix the code did not make: both branches are the same line. A reader clicking
`MEDTRONIC, INC.` ran the name matcher again and landed wherever that matcher points - which for a name
held by seven DUNS is not the entity they chose.

Measured on the box 2026-12-05: **108 company names are held by more than one DUNS**. The worst:

    STERIS CORPORATION          7 DUNS
    MEDTRONIC, INC.             7 DUNS
    LIFE TECHNOLOGIES CORP      5
    Hologic, Inc.               5
    BECTON, DICKINSON AND CO    5

So `?duns=` is not a convenience - it is the only way to address one of those rows.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import _same_name_family_block  # noqa: E402


def test_the_other_entities_are_addressed_by_duns():
    html = _same_name_family_block("medtronic", [
        {"name": "MEDTRONIC, INC.", "duns": "006261481", "devices": 29841},
        {"name": "Covidien LP", "duns": "058614483", "devices": 8574},
    ])
    assert "?duns=006261481" in html
    assert "?duns=058614483" in html
    # and never the name form, which is exactly the ambiguity this list exists to resolve
    assert "?q=MEDTRONIC" not in html


def test_an_entry_without_a_duns_falls_back_to_the_name():
    """Older payloads and the containment branch carry no DUNS; a name link is better than nothing."""
    html = _same_name_family_block("abbott", [
        {"name": "ABBOTT VASCULAR INC.", "devices": 1876},
    ])
    assert "?q=ABBOTT%20VASCULAR" in html


def test_the_block_still_refuses_to_sum_entities():
    html = _same_name_family_block("medtronic", [
        {"name": "MEDTRONIC, INC.", "duns": "006261481", "devices": 29841},
    ])
    assert "不能相加当集团总数" in html, (
        "the block must keep saying that these entities are not a group total")
