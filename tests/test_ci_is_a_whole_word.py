"""Round 367 — "ci " in the statistics markers is a substring match, so "da vinci " tripped it.

Measured on a 300-sidecar sample (after round 366): 814 values dropped by the statistics filter; 545
clauses contained the substring "ci " but only 472 were confidence-interval style. The remaining 73
came from "da vinci scope platform" (…vinci  → "ci "). Round 367 strips markers before the isalpha
classification, so "ci " becomes the whole word "ci": 95% CI still matches (472), "vinci " no longer.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

specs = pytest.importorskip("medradar.radar.specs")


def _values(text: str) -> list[tuple[str, str]]:
    return [(p.value, p.unit) for p in specs.extract_parameters(text)]


def test_da_vinci_is_not_a_confidence_interval():
    text = "The da vinci scope platform has a 90 mm endoscope."
    assert ("90", "mm") in _values(text)


def test_a_confidence_interval_is_still_filtered():
    text = ("In the study 120 patients had sensitivity 95% CI (0.97 to 0.99).")
    assert _values(text) == []


def test_the_stripped_marker_is_whole_word_in_source():
    source = (ROOT / "medradar" / "radar" / "specs.py").read_text(encoding="utf-8")
    assert "m.strip().isalpha()" in source
