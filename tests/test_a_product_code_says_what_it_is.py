r"""A product code is three letters unless FDA says what it is.

Round 532. Measured 2026-12-09 on the day's ten clearances: every row printed 「产品码 OLO」 and stopped there. A reader
who does not already know that `OLO` is

    Orthopedic Stereotaxic Instrument · Neurology · Class 2 · 882.4560

was given three letters. **The class is the part that decides how much a clearance weighs** — a Class 3 clearance and a
Class 2 one are different kinds of news, and the founder's criterion is about knowing which changes matter.

**Why a lookup and not a count.** Counting devices per code was measured at **1.6 s (491 rows) to 4.1 s (86,306 rows)**
for a `LIKE` over `udi_device.product_codes`; ten clearances would add 16–40 s to the 07:00 run. `product_code_class`
answers a direct lookup in **0.000–0.001 s** for every code tried. The class table is the cheap half of the same
question, so it is the half that goes on the page.

**Measured through the real pipeline** against the real register:

    OLO  Orthopedic Stereotaxic Instrument · Neurology · 类 2
    JWH  Prosthesis, Knee, Patellofemoral… · Orthopedic · 类 2

and rendered on a row as

    产品码 OLO：Orthopedic Stereotaxic Instrument · Neurology · FDA 2 类 · 882.4560
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

_SPEC = importlib.util.spec_from_file_location("daily_collect_codes", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dc)

COLLECTOR = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
DAILY = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")


def test_the_code_is_promoted_out_of_the_summary():
    """It only ever existed inside 「K 号 … · 产品码 OLO」, so the field was always empty."""
    items = [{"kind": "clearance", "summary": "K 号 K262177 · 决定日 2026-11-30 · 产品码 OLO"}]
    dc.attach_product_codes(items, None)  # no db: promotion still happens
    assert items[0].get("product_code") == "OLO"


def test_a_non_clearance_row_is_not_given_a_code():
    items = [{"kind": "merger", "summary": "K 号 K1 · 产品码 OLO"}]
    dc.attach_product_codes(items, None)
    assert "product_code" not in items[0]


def test_an_unknown_code_leaves_the_row_alone():
    """`{}` for a code FDA does not describe — the caller then prints the code alone, as before."""
    got = dc.product_code_context(None, ["OLO"])
    assert got == {}


def test_the_lookup_is_one_statement_for_the_whole_batch():
    """A per-code round trip is ten connects and ten query plans; the code does it in one."""
    body = COLLECTOR[COLLECTOR.index("def product_code_context("):]
    body = body[:body.index("\ndef ")]
    assert "IN ({placeholders})" in body
    assert "connect(" in body and body.count("connect(") == 1


def test_the_page_prints_the_class():
    item = {"kind": "clearance", "title": "X 获 510(k) 清关：Y",
            "summary": "K 号 K1 · 决定日 2026-11-30 · 产品码 OLO", "importance": 3,
            "published_raw": "2026-11-30", "product_code": "OLO",
            "product_code_context": {"device_name": "Orthopedic Stereotaxic Instrument",
                                     "medical_specialty": "Neurology", "device_class": "2",
                                     "regulation_number": "882.4560"},
            "sources": [{"name": "openFDA 510(k)", "url": "https://example.test/K1"}]}
    from medradar.radar import daily
    html = daily._item(item, "2026-12-09", {}, set())
    assert "Orthopedic Stereotaxic Instrument" in html
    assert "Neurology" in html
    assert "2 类" in html


def test_a_row_without_context_is_unchanged():
    from medradar.radar import daily
    item = {"kind": "clearance", "title": "X 获 510(k) 清关：Y", "summary": "S", "published_raw": "2026-11-30",
            "sources": [{"name": "n", "url": "https://example.test/K1"}]}
    html = daily._item(item, "2026-12-09", {}, set())
    assert "产品码 <b>" not in html


def test_the_code_is_a_field_of_its_own():
    """Round 532c. Measured 2026-12-09: ttach_product_codes found **0 of 10** clearances.

    The 510(k) builder wrote the code into summary — 「K 号 K261750 · 决定日 2026-11-27 · 产品码 QIH」 — and the model
    then replaced that summary with its own 25-character Chinese sentence. product_code was never a field, so
    nothing survived. It is captured at collection time now, before anything else touches the row.
    """
    builder = COLLECTOR[COLLECTOR.index('"k_number": k,'):]
    builder = builder[:builder.index('}')]
    assert '"product_code"' in builder


def test_the_field_wins_over_the_summary():
    """A row may carry both; the field is the one the model cannot rewrite."""
    items = [{"kind": "clearance", "product_code": "QIH",
              "summary": "产品码 OLO 已过期"}]
    dc.attach_product_codes(items, None)
    assert items[0]["product_code"] == "QIH"


def test_a_missing_code_says_it_came_from_the_source():
    """Round 533. Measured 2026-12-09: 9 of 10 clearances had a description and K262355 had none.

    Queried openFDA directly for that K number and the record itself returns product_code **as an empty string** —
    the source's gap, and 9/10 is its ceiling. A row that omits the line lets a reader conclude we did not look.
    """
    from medradar.radar import daily
    item = {"kind": "clearance", "title": "X 获 510(k) 清关：Y",
            "summary": "K 号 K1 · 决定日 2026-11-27 · 产品码 ", "k_number": "K1",
            "published_raw": "2026-11-27",
            "sources": [{"name": "openFDA 510(k)", "url": "https://example.test/K1"}]}
    html = daily._item(item, "2026-12-09", {}, set())
    assert "源上这一条没有给" in html
    assert "不是我们没查" in html


def test_the_note_is_only_for_clearances():
    """A merger row has no product code and must not be told it is missing one."""
    from medradar.radar import daily
    item = {"kind": "merger", "title": "A buys B", "summary": "S", "published_raw": "2026-12-08",
            "sources": [{"name": "n", "url": "https://example.test/1"}]}
    html = daily._item(item, "2026-12-09", {}, set())
    assert "源上这一条没有给" not in html
