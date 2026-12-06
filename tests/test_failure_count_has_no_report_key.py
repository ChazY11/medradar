"""The fifth shape exists and the data it needs does not. Both facts go on the page.

Round 276. Asked whether a failure count can be opened. Measured 2026-12-05:

    openFDA device/event.json  returns `mdr_report_key` and `report_number`  -> '10' for the first record
    maude_failure_index        348,742 rows, columns:
                               product_code, model_norm, brand_norm, event_type, date_received
    maude_code_scope            12,284 rows, columns:
                               company_key, codes, events, by_event, swept_codes, computed_at

**Neither of our tables keeps a report key.** So the page can count a company's failure events - 277,123 for
Medtronic since round 270 - and cannot open a single one of them, while every other number on the page can.

That is a gap in our harvest, not a property of the source: openFDA hands the key out with the record. The
page now says so in place, with the code names, so the next person to touch the harvest knows what to keep.
`_first_party_url("mdr", …)` lands the fix: when the key is stored, `detail.cfm?mdrfoi__id=<key>` renders
with no other change.

**`isdigit()` on purpose.** `mdr_report_key` is numeric; `report_number` is a different field (`MW5001234`
style) that would need its own search rather than this URL, and a loose rule would send that string to a page
that cannot resolve it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import _first_party_url, group_page  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="Medtronic", note="")


def _text(failures_total: int = 277123) -> str:
    html = group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "MEDTRONIC, INC.", "devices": 29841}], "queries": [], "timeline": [],
        "devices": 29841, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": 268,
        "clearance_coverage": {}, "failures": {"total": failures_total},
        "patents": {"held": 178, "sample": 980},
        "pma": {"numbers": 102, "available": True, "latest": []},
    })
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.split("<body>")[-1]))


def test_the_page_says_the_failure_count_cannot_be_opened():
    text = _text()
    assert "点不开单条记录" in text
    assert "mdr_report_key" in text
    assert "这是采集的缺口，不是源没有" in text


def test_a_zero_failure_count_does_not_carry_the_explanation():
    text = _text(failures_total=0)
    assert "点不开单条记录" not in text


def test_a_numeric_report_key_reaches_the_maude_detail_page():
    assert _first_party_url("mdr", "10") == \
        "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm?mdrfoi__id=10"


def test_a_report_number_is_not_treated_as_a_key():
    """`MW5001234` is `report_number`, a different field needing a different search."""
    for value in ("MW5001234", "", "x", "12a"):
        assert _first_party_url("mdr", value) == "", value
