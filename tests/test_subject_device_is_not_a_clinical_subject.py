"""Round 362 — "subject device" is the device under review, not a clinical trial subject.

Measured on K262933's sections: 「The subject device's bench-tested pulse width range of 108–208 µs
falls within both predicate ranges」. The statistics filter matched "subject" and dropped the value; the
page showed it in the excluded list as "208 µs (clinical statistics marker in the clause)" — a real
bench-tested spec. In a 300-document random sample, 80 of 883 statistics-filtered matches (14 documents)
were "subject device(s)" wording. The filter now removes that phrase before looking for markers;
「30 subjects were enrolled」 is still a clinical statistic.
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


def test_the_subject_device_bench_range_is_kept():
    text = ("The subject device's bench-tested pulse width range of 108-208 µs falls within both "
            "predicate ranges (BENCH TEST, p. 12).")
    assert ("208", "µs") in _values(text)


def test_the_plural_subject_devices_is_also_the_device_under_review():
    text = "The subject devices delivered 20 W and 30 W respectively."
    got = _values(text)
    assert ("20", "W") in got and ("30", "W") in got


def test_real_clinical_subjects_are_still_filtered():
    text = "In this study, 30 subjects were enrolled and received 2 mL."
    assert _values(text) == []


def test_the_rule_is_in_the_source():
    source = (ROOT / "medradar" / "radar" / "specs.py").read_text(encoding="utf-8")
    assert "_SUBJECT_DEVICE_RE" in source
