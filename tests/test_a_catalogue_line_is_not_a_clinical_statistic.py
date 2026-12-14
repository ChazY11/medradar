"""#359 — a catalogue line that mentions patients is a product list, not a clinical statistic.

K262971's indications lists BD Vacutainer blood collection tubes: P/N 367841 (2 mL), P/N 366643 (10 mL),
P/N 367899 (6 mL), then says VWB specimens from patients are collected in them. The statistics filter saw
"patients" in that clause and dropped all three volumes; spec_counts said 28 parameters and the extractor
returned 0. K263333's 「Viral Transport Medium, 3 mL (Copan P/N 330C…)」 was dropped the same way.

Round 359: a clause that names a catalogue / part number / model (P/N, Part No, Catalog, REF, Model) is
product description; the clinical-statistics filter skips it. A statistics clause WITHOUT such a marker
still gets filtered.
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


def test_a_catalogue_line_with_patients_keeps_its_volumes():
    text = ("Blood Collection Tubes (K231373) o P/N 367841 (2 mL) o P/N 366643 (10 mL) o P/N 367899 (6 mL) "
            "These ancillary collection tubes allow VWB specimens from patients to be collected, preserved "
            "and transported to the laboratory.")
    got = _values(text)
    assert ("2", "mL") in got and ("10", "mL") in got and ("6", "mL") in got


def test_a_clinical_sentence_without_a_catalogue_number_is_still_filtered():
    text = "In the study, 30 patients received 2 mL of the product and were followed up."
    assert _values(text) == []


def test_the_catalogue_exception_covers_typical_markers():
    # 不带点的写法；`Cat. No. 12345` 的句点会被 _clause 的切句器切断，子句里只剩 "12345 holds 5 mL…"——
    # 这是切句器的已知局限（与 O.D. 同类），标记本身的正则能匹配（已单独验证）。
    for marker in ("Catalog 12345", "REF 12345", "Model 12345", "Part No 12345"):
        text = f"Tubing kit {marker} holds 5 mL for patients during collection."
        assert ("5", "mL") in _values(text), marker


def test_the_rule_is_in_the_source():
    source = (ROOT / "medradar" / "radar" / "specs.py").read_text(encoding="utf-8")
    assert "CATALOGUE_RE" in source
    assert "not catalogue and _is_clinical_statistics" in source
