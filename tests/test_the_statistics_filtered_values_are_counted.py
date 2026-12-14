"""Round 360 — the two filters that used to drop quietly (clinical statistics, boilerplate) are counted.

Measured on K262971 before round 359: its BD Vacutainer clause with "patients" was dropped by
_is_clinical_statistics as a bare `continue` — `rejected` stayed 0 and no example existed, so the only
visible number was spec_counts = 28 while the page showed no values. Round 359 fixed that particular
clause; round 360 makes the remaining exclusions visible: a count (`excluded_statistics_boilerplate`)
and up to eight examples, kept separate from `rejected_implausible` (which keeps its narrower meaning).
"""

from __future__ import annotations

import pathlib
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

specs = pytest.importorskip("medradar.radar.specs")


def _diag(text: str) -> dict:
    d: dict = {}
    specs.extract_parameters(text, diagnostics=d)
    return d


def test_a_statistics_clause_is_counted_and_kept_as_an_example():
    text = "In the study, 30 patients received 2 mL of the product and were followed up."
    d = _diag(text)
    assert d["rejected"] == 0, "统计过滤不等于 rejected（rejected 只覆盖不可能/裸百分比）"
    assert d["excluded_statistics"] == 1
    assert d["excluded_examples"][0]["value"] == "2"
    assert "study" in d["excluded_examples"][0]["sentence"]


def test_a_boilerplate_clause_is_counted_too():
    text = "*DO NOT SEND YOUR COMPLETED FORM TO THE PRA STAFF EMAIL ADDRESS BELOW.* The burden time is 79 hours."
    d = _diag(text)
    assert d["excluded_boilerplate"] == 1
    assert d["excluded_examples"][0]["why"] == "boilerplate / page furniture"


def test_specs_from_sections_accumulates_the_excluded_count():
    result = specs.specs_from_sections("K1", {
        "indications": "In the study, 30 patients received 2 mL of the product and were followed up."})
    assert result.excluded == 1
    assert result.excluded_examples
    out = result.to_dict()
    assert out["excluded_statistics_boilerplate"] == 1
    assert out["excluded_examples"][0]["value"] == "2"


def test_the_page_renders_the_excluded_block():
    pages = pytest.importorskip("medradar.radar.pages")
    html = pages._rejected_block({
        "rejected_examples": [],
        "excluded_statistics_boilerplate": 2,
        "excluded_examples": [
            {"value": "5", "unit": "%", "why": "clinical statistics marker in the clause",
             "sentence": "The study of 30 patients showed 5 % improvement."}],
    })
    assert "因临床统计 / 样板文被排除" in html
    assert "<b>2</b> 条" in html
    assert "clinical statistics marker" in html
