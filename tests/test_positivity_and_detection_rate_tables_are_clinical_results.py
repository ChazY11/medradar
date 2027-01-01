"""Analytical positivity/detection-rate result tables are study outcomes, not device specifications."""
from __future__ import annotations

import pytest

from medradar.radar import specs


@pytest.mark.parametrize(
    ("clause", "excluded_statistics"),
    (
        (
            "The final LoD, a concentration producing 95% positivity, was confirmed by testing twenty replicates.",
            1,
        ),
        (
            "The final LoD for each RSV strain was established as the lowest concentration achieving at least 95% positivi ty.",
            1,
        ),
        (
            "RSV Subtype Strain LoD (TCID 50/mL) Positive Rate A RSV-A 60/60 (100%) RSV-B 60/60 (100%)",
            2,
        ),
        (
            "The lowest concentration of each strain that resulted in 100% detection (3/3) is presented below.",
            1,
        ),
        (
            "RSV Subtype Strain Lowest Concentration with 100% Detection A RSV-A 4.71 x10 1 TCID 50 /mL",
            1,
        ),
        ("All samples tested demonstrated 100% positivity.", 1),
        (
            "Positive Agreement (RSV positive/Total tested) 100% (9/9) 100% (9/9)",
            2,
        ),
        (
            "Substance Concentration Tested Diluted with positive sample (positive / total test) "
            "Purified mucin protein 2.5mg/mL Whole Blood 4% 9/9 9/9",
            2,
        ),
        (
            "Results Samples Positive Agreement % (Positive/Total tested) Overall Positive Detection % "
            "True negative sample (Diluent only) 0%(0/60) 0%(0/180)",
            2,
        ),
    ),
)
def test_positivity_detection_and_positive_agreement_tables_are_counted_as_statistics(
    clause: str, excluded_statistics: int
):
    assert specs._is_clinical_statistics(clause) is True
    diagnostics: dict = {}
    assert specs.extract_parameters(clause, diagnostics=diagnostics) == []
    assert diagnostics["excluded_statistics"] == excluded_statistics
    assert diagnostics["rejected"] == 0
    assert diagnostics["excluded_unreadable"] == 0


@pytest.mark.parametrize(
    ("clause", "expected"),
    (
        (
            "The test result should be read at 10 -20 minutes after adding the extracted sample is added into the specimen well.",
            [("20", "min", "time")],
        ),
        ("Tube sealed with foil film containing 2 mL of extraction buffer", [("2", "mL", "volume")]),
        ("Same Time to Result 10 -20 minutes", [("20", "min", "time")]),
        ("Swabs were stored at - 20 o C for 24 hours and then thawed.", [("24", "h", "time")]),
        (
            "Twenty replicates of the positive samples were tested fresh and stored for 40 minutes at room temperature.",
            [("40", "min", "time")],
        ),
        ("Test Results of Positive Swab Specimens after 24 hours", [("24", "h", "time")]),
        (
            "Positive airway pressure 5 cmH2O to 30 cmH2O",
            [("5", "cmH2O", "pressure"), ("30", "cmH2O", "pressure")],
        ),
        ("Motion detection range 0.1 m to 10 m", [("0.1", "m", "length"), ("10", "m", "length")]),
    ),
)
def test_time_to_result_storage_times_interference_volumes_and_device_specs_survive(
    clause: str, expected: list
):
    assert specs._is_clinical_statistics(clause) is False
    diagnostics: dict = {}
    found = specs.extract_parameters(clause, diagnostics=diagnostics)
    assert [(p.value, p.unit, p.quantity) for p in found] == expected
    assert diagnostics["excluded_statistics"] == 0


def test_accuracy_tolerance_still_bypasses_the_statistics_filter():
    diagnostics: dict = {}
    found = specs.extract_parameters("Basal accuracy ±5% at 1 U/hr", diagnostics=diagnostics)
    assert [(p.value, p.unit, p.quantity) for p in found] == [("5", "%", "percentage")]
    assert diagnostics["excluded_statistics"] == 0
