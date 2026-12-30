"""Round124: recover companies from issued-capital/noncontrolling-interest phrases.

Measured production SEC acquisitions 2026-12-30: even after PR2360 these targets
remained ownership descriptions ("all", "the entire issued share capital",
"its remaining interest", "the remaining noncontrolling interest").  Recover the
entity after of/in, while retaining ordinary company-name words like of/for.
"""
from __future__ import annotations

import pytest

from medradar.intelligence.events.extract import extract_acquisitions

URL = "https://example.invalid/filing.htm"


def _extract(text: str, acquirer: str = "Example Holdings Inc."):
    return extract_acquisitions(text, acquirer_name=acquirer, source_url=URL, source_type="sec_10q")


@pytest.mark.parametrize(("text", "acquirer", "target", "raw"), [
    (
        'Subsequent Event On April 17, 2026, the Company acquired all of the issued share capital of '
        'LEX Diagnostics Limited ("LEX Diagnostics"), a privately held company, for cash consideration '
        'of approximately $ 100 million.',
        "QuidelOrtho",
        "LEX Diagnostics Limited",
        "all of the issued share capital of LEX Diagnostics Limited",
    ),
    (
        'Acquisition On April 17, 2026, the Company acquired the issued share capital of '
        'LEX Diagnostics Limited ("LEX Diagnostics"), a privately held molecular diagnostics company.',
        "QuidelOrtho",
        "LEX Diagnostics Limited",
        "the issued share capital of LEX Diagnostics Limited",
    ),
    (
        "On July 21, 2025, Lantheus Radiopharm UK acquired the entire issued share capital of "
        "Lantheus Biosciences pursuant to the LMI Purchase Agreement with Life Medical.",
        "Lantheus Radiopharm UK",
        "Lantheus Biosciences",
        "the entire issued share capital of Lantheus Biosciences pursuant to the LMI Purchase Agreem",
    ),
    (
        "During the year ended December 31, 2025, the Company acquired the remaining noncontrolling "
        "interest of Vectorious for $ 233.7 million, increasing the Company's total ownership from 61 % to 100 %.",
        "Edwards Lifesciences",
        "Vectorious",
        "the remaining noncontrolling interest of Vectorious for $ 233",
    ),
    (
        "During the three months ended March 31, 2025, the Company acquired its remaining interest in NMP.",
        "GE HealthCare",
        "NMP",
        "its remaining interest in NMP",
    ),
    (
        "On March 18, 2026, the Company acquired the stock of Intelerad for approximately $ 2.",
        "GE HealthCare",
        "Intelerad",
        "the stock of Intelerad for approximately $ 2",
    ),
])
def test_ownership_descriptions_resolve_to_the_company(text, acquirer, target, raw):
    events = _extract(text, acquirer)
    assert len(events) == 1
    people = [(entity.role, entity.name) for entity in events[0].entities]
    assert people == [("acquirer", acquirer), ("target", target)]
    assert events[0].entities[1].raw == raw


@pytest.mark.parametrize(("text", "expected"), [
    (
        "On May 1, 2026, we completed our acquisition of all of the outstanding shares of Bank of America Corporation.",
        "Bank of America Corporation",
    ),
    (
        "On May 1, 2026, we completed our acquisition of the entire issued share capital of Institute for Medical Research.",
        "Institute for Medical Research",
    ),
])
def test_company_name_words_of_and_for_are_not_over_trimmed(text, expected):
    events = _extract(text)
    assert len(events) == 1
    assert events[0].entities[1].name == expected


def test_share_purchase_strips_disclosed_cash_consideration_but_keeps_the_company():
    event = _extract(
        "On May 1, 2026, we completed our acquisition of all of the outstanding shares of "
        "Acme Holdings for cash consideration of approximately $ 250 million.")[0]
    assert event.entities[1].name == "Acme Holdings"
    assert event.entities[1].raw.startswith("all of the outstanding shares of Acme Holdings for cash consideration of approximately $ 25")
    assert event.entities[1].raw.endswith("$ 25")


def test_asset_rights_grant_names_the_product_line_not_generic_all_rights():
    event = _extract(
        "Through the acquisition of QBT on October 4, 2023, Zomedica acquired all rights to the "
        "TRUFORMA product line for both human and animal applications.", "Zomedica")[0]
    assert event.entities[0].name == "Zomedica"
    assert event.entities[1].name == "TRUFORMA product line"
    assert event.entities[1].raw == "all rights to the TRUFORMA product line for both human and animal applications"


def test_future_worldwide_rights_grant_keeps_asset_name_words_intact():
    event = _extract(
        "On May 1, 2026, Example Holdings Inc. acquired worldwide rights to Ready for Life platform.")[0]
    assert event.entities[1].name == "Ready for Life platform"


@pytest.mark.parametrize("target", [
    "the remaining noncontrolling interest",
    "its remaining interest",
    "the entire issued share capital",
    "all of the issued share capital",
])
def test_standalone_ownership_phrases_do_not_become_targets(target):
    assert _extract(f"On May 1, 2026, we completed our acquisition of {target}.") == []
