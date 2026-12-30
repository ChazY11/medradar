"""Clinical response/agreement/outcome tables must be excluded from manufacturer device specs."""
from __future__ import annotations

import pytest

from medradar.radar import specs


@pytest.mark.parametrize(
    ("clause", "excluded_percentages"),
    (
        ("Response category CR Major response 89% VGPR relative reduction 49%", 2),
        ("Concordance (95% CI) 64.2% 66.4% Weighted kappa 0.90", 3),
        ("Output Clinical Performance (Se/+P) QRS Detection 99.9% / 99.4%", 2),
        ("The readmission rate was 1.1% and 4.3% after hernia repair.", 2),
        ("A strong volumetric Pearson correlation with R = 0.93 [95% CI:", 1),
        ("showed a strong longitudinal matching rate of 87.5% exceeding the target", 1),
        ("The AUC change ranged from 0.004% to 0.054% (well below 5%).", 3),
        ("Characteristic Category N (%) or mean ± SD Sex Female 294 (55.1%) Male 211 (39.5%)", 2),
    ),
)
def test_clinical_response_and_demographic_percentages_are_counted_as_statistics(
    clause: str, excluded_percentages: int
):
    assert specs._is_clinical_statistics(clause) is True
    diagnostics: dict = {}
    assert specs.extract_parameters(clause, diagnostics=diagnostics) == []
    assert diagnostics["excluded_statistics"] == excluded_percentages
    assert diagnostics["rejected"] == 0


def test_mean_pm_sd_is_recognized_as_statistics_not_an_engineering_tolerance():
    assert specs._MEAN_SD_RE.search("Sex Female 294 (55.1%) mean ± SD") is not None
    assert specs._MEAN_SD_RE.search("Basal Accuracy ± 5% at 1 U/hr") is None


@pytest.mark.parametrize(
    ("clause", "expected"),
    (
        ("Basal Accuracy ± 5% at 1 U/hr when measured per IEC 60601 -2-24.", [("5", "%", "percentage")]),
        ("Insulin delivery error shall be less than or equal to 5% for a basal rate of 1.0 U/h.", [("5", "%", "percentage")]),
        ("UV transmittance UVB <5% UVA <50% Power +20.00 to -20.00D", [("5", "%", "percentage"), ("50", "%", "percentage")]),
        ("Humidity 15% to 95%, non - condensing Pressure 500 Pa to 1060 Pa", [("15", "%", "percentage"), ("95", "%", "percentage"), ("500", "Pa", "pressure"), ("1060", "Pa", "pressure")]),
    ),
)
def test_device_accuracy_humidity_and_transmittance_specs_survive(clause: str, expected: list):
    found = specs.extract_parameters(clause)
    assert [(p.value, p.unit, p.quantity) for p in found] == expected
