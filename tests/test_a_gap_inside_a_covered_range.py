"""R130 tests: a missing key inside a covered range is a different defect from one outside it."""

import sys

sys.path.insert(0, ".")
from tools.ops.key_range_coverage import classify, key_digits  # noqa: E402


def test_digits_are_read_out_of_the_observation_id():
    assert key_digits("mdr:50086458") == 50086458
    assert key_digits("510k:K260712") is None
    assert key_digits("") is None


def test_a_key_inside_the_lane_range_but_absent_is_a_coverage_gap():
    """The production shape: lane holds 50,644,957–51,511,674, the event key 50,086,458 is under it,
    a 2026 key 51,000,000 is inside it and still missing."""
    result = classify(event_keys=[51_000_000, 50_086_458],
                      lane_keys=[50_644_957, 51_511_674])
    assert result["covered_missing"] == 1
    assert result["outside_range"] == 1
    assert result["in_lane"] == 0


def test_a_key_that_is_present_counts_as_in_lane():
    result = classify(event_keys=[50_700_000], lane_keys=[50_644_957, 50_700_000, 51_511_674])
    assert result["in_lane"] == 1
    assert result["covered_missing"] == 0


def test_an_empty_lane_makes_every_key_outside_range_rather_than_missing():
    """No observations at all is a coverage gap of a different size; it must not be reported as 「在区间内缺失」."""
    result = classify(event_keys=[1, 2], lane_keys=[])
    assert result["outside_range"] == 2
    assert result["covered_missing"] == 0
    assert result["lane_low"] is None
