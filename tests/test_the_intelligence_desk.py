r"""The intelligence desk: an event record a reader can check without having searched for anything.

Round 357, first delivery under founder directive 002. `intelligence.py` already held the editorial vocabulary -
ARCHIVE / CANDIDATE / INTELLIGENCE, derived novelty including `FIRST_DISCOVERED_HISTORICAL`, and the
`_what_happened` / `_why_it_matters` / `_uncertainty` fields. What it fed was `/radar`, and that page says of itself:

    「NEW」只说明这条记录是第一次出现在我们的台账里，不说明它是刚发生的新闻或监管决定

So the material and the vocabulary existed and the **product** was still a change log beside a search box. `intel.py`
is the reader-facing layer: `/intel` lists the records, `/intel/<id>` answers 「发生了什么、影响谁、依据在哪、还有什么
不知道」 for someone who arrived with no query.

**Three rules the tests enforce, all from the directive's editorial standard.**

1. **Status is part of the fact.** `COMPLETED` and `SIGNED_NOT_CLOSED` render as different badges on different rows.
   The first record's TingSN transaction is `SIGNED_NOT_CLOSED` because the 10-Q says 「expected to close during the
   fourth quarter of 2026」 - so the page may not say 「波士顿科学收购了霆升」.

2. **Backfill is labelled.** `novelty: FIRST_DISCOVERED_HISTORICAL` renders a banner saying this is a historical
   supplement and not a live find. The events happened 2026-08-24 and 2026-09-11; MedRadar read them 2026-12-06.

3. **Numbers are read, not stored.** The event file carries editorial content and identifiers only. Every device
   count, product code and brand name on the page comes from `reference_slim.db` at render time. A hand-typed count
   in JSON drifts the first time the store refreshes - the defect this repository spent twenty rounds cataloguing.

The first record was measured against the production store:

    波士顿科学（集团，3 个法人）   12,862 台器械 · 220 个产品码
    新光维医疗 / Scivita          105 台 · 19 个产品码（GCJ 34 · EOQ 22 · FCL 19 · LQR 18 …）
    江苏霆升 / TingSN               2 台 · 3 个产品码（OBJ 血管内超声导管 · IYO/IYN 超声成像）

**And the product codes make the strategic point the prose only asserts**: the acquirer's top endoscopy code is
`MNL 416` - *Accessories, Cleaning Brushes, For Endoscope*, i.e. consumables for reusable scopes - while Scivita's
105 devices are single-use scopes, biopsy forceps and stone baskets. Complementary lines, visible in the register.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import intel  # noqa: E402

# The record is editorial source and lives in the package: data/ is .gitignore-excluded, and the first
# commit of the record silently skipped the file under data/ - the page worked only where the file existed.
EVENTS = ROOT / "medradar" / "radar" / "intel" / "events.json"
ALLOWED_STATUS = {"COMPLETED", "SIGNED_NOT_CLOSED", "ANNOUNCED_ONLY", "MIXED"}


def _payload() -> dict:
    return json.loads(EVENTS.read_text(encoding="utf-8"))


def _page() -> str:
    events, _ = intel.load_events(EVENTS)
    return intel.event_page(events[0])


def test_the_record_files_parse_and_carry_the_fields_the_page_needs():
    events, generated = intel.load_events(EVENTS)
    assert generated
    assert len(events) == 1
    event = events[0]
    for field in ("id", "headline", "one_line", "novelty", "discovered_at", "facts", "entities",
                  "primary_evidence", "analysis", "unknowns", "monitor"):
        assert event.get(field), field


def test_every_fact_has_a_status_from_the_allowed_set():
    """The directive forbids conflating a signed deal with a completed one."""
    for event in _payload()["events"]:
        for fact in event["facts"]:
            assert fact["status"] in ALLOWED_STATUS, fact["status"]


def test_the_tingsn_transaction_is_not_marked_completed():
    event = _payload()["events"][0]
    tingsn = [f for f in event["facts"] if "TingSN" in f["statement"] or "霆升" in f["statement"]]
    assert tingsn, "the TingSN fact is missing"
    assert all(f["status"] != "COMPLETED" for f in tingsn)
    assert any(f["status"] == "SIGNED_NOT_CLOSED" for f in tingsn)


def test_the_scivita_transaction_is_marked_completed():
    event = _payload()["events"][0]
    scivita = [f for f in event["facts"] if "Scivita" in f["statement"]]
    assert scivita
    assert any(f["status"] == "COMPLETED" for f in scivita)


def test_no_count_is_stored_in_the_event_file():
    """Devices, product codes and brand names must come from the store, not from JSON."""
    text = EVENTS.read_text(encoding="utf-8")
    assert "105 台" not in text and "12,862" not in text
    assert "台器械" not in text.split('"facts"')[0], "editorial content must not carry device counts"


def test_the_backfill_banner_renders():
    page = _page()
    assert "历史补录，不是实时发现" in page


def test_the_page_separates_the_two_statuses_visibly():
    page = _page()
    assert "已完成" in page and "已签约 · 未交割" in page


def test_an_entity_without_an_identifier_says_so_instead_of_printing_zero():
    reading = intel.entity_readings(None, {"label": "无标识", "role": "标的"})
    assert reading["available"] is False
    assert reading["reason"]
    assert reading["devices"] == 0


def test_the_source_url_is_a_first_party_document():
    event = _payload()["events"][0]
    urls = [item.get("url", "") for item in event["primary_evidence"]]
    assert any("sec.gov" in url for url in urls), urls


def test_the_sec_access_note_is_recorded():
    """403 to an undeclared UA is why the fetch worked only after setting one; keep the recipe."""
    event = _payload()["events"][0]
    notes = " ".join(str(item.get("access_note") or "") for item in event["primary_evidence"])
    assert "User-Agent" in notes or "UA" in notes


def test_judgements_are_labelled_as_judgements():
    """Two strengths, and the weaker one says so.

    分析判断 is a reading of the register. 推断 is weaker: it rests on a brand name, which is the
    manufacturer's own wording rather than a regulatory field. Collapsing them into one label would let
    「Single-use」 in a product name carry the same weight as a product-code count.
    """
    event = _payload()["events"][0]
    assert event["analysis"]
    labels = [claim["confidence"] for claim in event["analysis"]]
    for label in labels:
        assert label.startswith(("分析判断", "推断")), label
    assert any(label.startswith("分析判断") for label in labels)
    assert any(label.startswith("推断") for label in labels), "the weakest inference must be marked as one"


def test_unknowns_are_listed_rather_than_omitted():
    event = _payload()["events"][0]
    assert len(event["unknowns"]) >= 3
    assert any("交割" in item for item in event["unknowns"])


def test_the_index_page_links_each_record():
    events, generated = intel.load_events(EVENTS)
    page = intel.index_page(events, generated_at=generated)
    assert "/intel/bsx-scivita-tingsn-2026" in page


def test_an_empty_desk_says_it_is_empty_rather_than_quiet():
    """Our empty file and a quiet news day are different facts and must not read the same."""
    page = intel.index_page([], generated_at="")
    assert "还没有情报记录" in page
    assert "不是「今天没有新闻」" in page
