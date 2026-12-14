"""Round 366 — a statistics marker must be a word, not a substring.

Measured on a 300-sidecar sample on production 2026-12-14: 830 values were dropped by the
clinical-statistics filter. Two large false positives came from substring matching:

    "trial"  in "EDAP Technomed, Inc … Industrial Oaks Blvd"  -> the whole "Probe length 60.9 mm … Probe
             diameter 38.4 mm …" sentence was dropped (K172285)
    "mean"   in "is meant to allow … 7 mm maximum advancement" -> a device dimension dropped

Round 366: single-word markers (isalpha) now match whole words only (no letter before/after); multi-word
or punctuated markers ("adverse event", "p <", "ci ") keep substring matching. On the sample this frees
16 of 830 filtered values (≈2 %), all of them real dimensions.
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


def test_industrial_does_not_trip_the_trial_marker():
    text = "EDAP Technomed Industrial Oaks Blvd, Suite 110. Probe length 60.9 mm."
    assert ("60.9", "mm") in _values(text)


def test_meant_does_not_trip_the_mean_marker():
    text = "The extra millimeter (7 mm) is meant to allow for more advancement."
    assert ("7", "mm") in _values(text)


def test_a_real_trial_sentence_is_still_filtered():
    text = "In the trial, 30 patients received 2 mL of the product."
    assert _values(text) == []


def test_a_real_mean_value_is_still_filtered():
    text = "Mean 32 mm (range 20 - 37.7)."
    assert _values(text) == []


def test_multiword_markers_still_match_their_plurals():
    text = "Adverse events occurred in 5 % of subjects and were followed up."
    assert _values(text) == []
