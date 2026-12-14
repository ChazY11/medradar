"""Dot #571 — the quantity is a property of the sentence, not only of the unit.

Measured on production 2026-12-14, /device?q=K212301 (Sonicision 7, 510(k) K212301):

    厂家自己写的规格 本次提取 20 条 … 按量归组
    量: length · 20 条 · 100%   →  7 mm, 5 mm, 13 cm, 26 cm, 39 cm, 48 cm ...
    title: "The device can be used to coagulate isolated vessels up to and including 7 mm in diameter …"

7 mm here is the vessel diameter the instrument can seal, not a length of the device. The quantity was
taken from the unit alone (mm → length), so the three diameter values and the 13 cm device length sat in
one group, and the "quantity" column told a reader nothing about what the number measures.

Rule: a length unit whose clause says diameter / diam. / O.D. / Ø is a diameter.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

specs = pytest.importorskip("medradar.radar.specs")


def _by_value(text: str) -> dict[str, str]:
    return {p.value: p.quantity for p in specs.extract_parameters(text)}


def test_a_vessel_diameter_is_not_a_length():
    text = ("The device can be used to coagulate isolated vessels up to and including 7 mm in diameter, "
            "using the minimum mode.")
    assert _by_value(text).get("7") == "diameter"


def test_a_device_length_stays_a_length():
    text = "The Sonicision 7 13 cm device is also indicated for use in otorhinolaryngologic procedures."
    assert _by_value(text).get("13") == "length"


def test_outer_diameter_marks_a_diameter_too():
    text = "The sheath has an outer diameter of 4.5 mm in the delivery system."
    assert _by_value(text).get("4.5") == "diameter"


def test_other_units_are_untouched():
    text = "The generator delivers 55.5 kHz and a working pressure of 15 psi."
    got = _by_value(text)
    assert got.get("55.5") == "frequency"
    assert got.get("15") == "pressure"


def test_the_extractor_carries_the_original_sentence():
    """值必须带得走它自己那一句原文（页面悬停要能核对）。"""
    text = ("The device can be used to coagulate isolated vessels up to and including 7 mm in diameter, "
            "using the minimum mode.")
    param = [p for p in specs.extract_parameters(text) if p.value == "7"][0]
    assert "7 mm in diameter" in param.sentence


def test_the_rule_is_in_the_source():
    source = (ROOT / "medradar" / "radar" / "specs.py").read_text(encoding="utf-8")
    assert "_DIAMETER_CUE" in source
    assert 'quantity = "diameter"' in source
