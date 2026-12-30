"""Regulatory "subject of this 510(k)/submission" wording names the device, not a trial participant."""
from __future__ import annotations

import pytest

from medradar.radar import specs


SWICS = (
    "The SWICS configuration subject of this 510(k) is designed to be compatible with "
    "10 mm laparoscopes and 12 mm trocars."
)


def test_real_swics_compatibility_dimensions_survive_the_clinical_statistics_filter():
    diagnostics: dict = {}
    found = specs.extract_parameters(SWICS, diagnostics=diagnostics)
    assert [(item.value, item.unit) for item in found] == [("10", "mm"), ("12", "mm")]
    assert diagnostics["excluded_statistics"] == 0
    assert diagnostics["excluded_boilerplate"] == 0
    assert diagnostics["rejected"] == 0
    assert diagnostics["excluded_unreadable"] == 0
    assert all("subject of this 510(k)" in item.sentence for item in found)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The device that is the subject of this premarket notification emits 10 mW.", ("10", "mW")),
        ("The subject of this submission includes a 5 mm lumen.", ("5", "mm")),
        ("The subject of this application weighs 2 kg.", ("2", "kg")),
        ("The subject of the 510(k) has a 4 cm handle.", ("4", "cm")),
    ],
)
def test_regulatory_document_subject_phrases_do_not_trigger_clinical_filtering(text, expected):
    diagnostics: dict = {}
    found = specs.extract_parameters(text, diagnostics=diagnostics)
    assert expected in [(item.value, item.unit) for item in found]
    assert diagnostics["excluded_statistics"] == 0


@pytest.mark.parametrize(
    "text",
    [
        "In this study, 30 subjects were enrolled and received 2 mL.",
        "The subjects of this study received 2 mL of the product.",
        "The subject of this trial received 2 mL of the product.",
        "The subject's blood pressure was measured as 90 mmHg.",
    ],
)
def test_clinical_subjects_remain_filtered_after_the_regulatory_phrase_exemption(text):
    diagnostics: dict = {}
    assert specs.extract_parameters(text, diagnostics=diagnostics) == []
    assert diagnostics["excluded_statistics"] >= 1
