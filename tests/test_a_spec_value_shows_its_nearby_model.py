"""#571 / round 355 — a spec value should say which model code sits next to it in the original.

Measured on K212301's device_description (2026-12-14), a flattened table:

    Sonicision 7 … Dissector 5 mm - 13 cm SCD7A13
    Sonicision 7 … Ultrasonic Dissector 5 mm - 26 cm SCD7A26

The value 13 cm is followed on the same line by SCD7A13. The page now shows that code labelled
「紧邻型号」 — textual adjacency in the manufacturer's own sentence, NOT a confirmed applicability claim
(one sentence lists four models' lengths). When no code follows, nothing is shown.
"""

from __future__ import annotations

import pathlib
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

specs = pytest.importorskip("medradar.radar.specs")
pages = pytest.importorskip("medradar.radar.pages")

TABLE = ("Sonicision 7 Curved Jaw Cordless Ultrasonic Dissector 5 mm - 13 cm SCD7A13\n"
         "Sonicision 7 Curved Jaw Cordless Ultrasonic Dissector 5 mm - 26 cm SCD7A26\n")


def _hints(text: str) -> dict[str, str]:
    return {p.value + " " + p.unit: p.catalog_hint for p in specs.extract_parameters(text)}


def test_the_code_right_after_the_value_is_kept():
    got = _hints(TABLE)
    assert got.get("13 cm") == "SCD7A13"
    assert got.get("26 cm") == "SCD7A26"


def test_no_code_after_the_value_means_no_hint():
    got = _hints("The device can be used to coagulate isolated vessels up to and including 7 mm in diameter.")
    assert got.get("7 mm") == ""


def test_a_code_on_the_next_line_is_not_attached():
    got = _hints("The device is 13 cm long.\nSCD7A13 is the catalogue number.")
    assert got.get("13 cm") == ""


def test_to_dict_carries_the_hint():
    param = [p for p in specs.extract_parameters(TABLE) if p.unit == "cm" and p.value == "13"][0]
    assert param.to_dict()["catalog_hint"] == "SCD7A13"


def _summary():
    return SimpleNamespace(
        gap=None, text_source="文本", text_chars=100, decision_date="2021-11-15",
        decision_code="SESE", date_received="2021-07-23", index_device_name=None,
        index_applicant=None, sections={"device_description": TABLE},
    )


def test_the_page_shows_the_nearby_model_and_says_it_is_not_a_conclusion():
    specs_dict = {
        "count": 1, "rejected_implausible": 0,
        "by_quantity": {"length": [{
            "value": "13", "unit": "cm", "quantity": "length", "section": "device_description",
            "sentence": "Sonicision 7 … 5 mm - 13 cm SCD7A13",
            "offset": 60, "catalog_hint": "SCD7A13"}]},
        "document_sections": ["device_description"],
    }
    page = pages._clearance_block("K212301", _summary(), specs_dict)
    assert "紧邻型号 SCD7A13" in page
    assert "不是已确认" in page
