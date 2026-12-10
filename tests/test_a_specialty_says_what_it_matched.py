"""Round 730: the specialty matcher, and the exclusions that came from reading its own output.

The first production run returned 15 matches in a 30-day window. Read by hand, five were wrong, and the
wrong ones were not random - they were two families:

  'monitoring' also names glucose meters    Eversense CGM · TRUE METRIX self monitoring blood glucose
  'valve' also names bag-valve-masks        ButterflyBVM Resuscitator

So the lists gained an `exclude` field rather than a footnote, and the module docstring carries the
before/after so the next session does not have to re-measure what this one measured.

The tests below pin the four adjudications plus the honesty rule: the words travel with the result.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.radar.specialties import BY_KEY, SPECIALTIES, digest, digests, matches


def test_a_glucose_meter_is_not_patient_monitoring():
    """Measured 2026-12-11: two of five 'monitoring' hits were IVD. They belong to a different question."""
    for title in ("Senseonics Eversense 365 Continuous Glucose Monitoring",
                  "Trividia TRUE METRIX GO Self Monitoring Blood Glucose System"):
        assert matches(title, BY_KEY["patient_monitoring"]) == [], title


def test_a_sedation_monitor_is_patient_monitoring():
    assert matches("Masimo Smart SedLine Sedation Monitor", BY_KEY["patient_monitoring"])


def test_a_bag_valve_mask_is_not_a_heart_valve():
    """`valve` alone matched an airway device. The list now names only the cardiac forms."""
    assert matches("ButterflyBVM Single-Use Bag-Valve-Mask Resuscitator",
                   BY_KEY["cardiovascular"]) == []
    assert matches("Edwards SAPIEN 3 heart valve replacement", BY_KEY["cardiovascular"])
    assert matches("Medtronic Resolute Onyx Zorbolimus-Eluting Coronary Stent",
                   BY_KEY["cardiovascular"])


def test_the_words_that_decided_a_result_travel_with_it(tmp_path):
    """A reader is entitled to know what 'relevant' was taken to mean."""
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(str(path))
    connection.execute(
        "CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, event_type TEXT, title TEXT,"
        " event_date TEXT, first_detected_at TEXT, source_id TEXT, importance REAL,"
        " confidence REAL, evidence_json TEXT)")
    connection.execute(
        "INSERT INTO intel_event VALUES('e1','regulatory_approval',"
        "'Masimo Smart SedLine Sedation Monitor','2026-12-10','2026-12-10T00:00:00+00:00',"
        "'openfda_510k',0.9,0.8,'[{\"url\":\"https://example.test/k\"}]')")
    connection.commit()
    connection.close()

    result = digest(path, BY_KEY["patient_monitoring"], days=7)
    payload = result.as_dict()
    assert payload["matched"] == 1
    assert "monitor" in [word.lower() for word in payload["words"]]
    assert payload["items"][0]["matched_words"] == ["Monitor"]
    assert payload["items"][0]["evidence"] == ["https://example.test/k"]
    assert "没有重要性评分" in payload["note"]


def test_an_empty_window_says_it_is_empty_rather_than_quiet(tmp_path):
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(str(path))
    connection.execute(
        "CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, event_type TEXT, title TEXT,"
        " event_date TEXT, first_detected_at TEXT, source_id TEXT, importance REAL,"
        " confidence REAL, evidence_json TEXT)")
    connection.commit()
    connection.close()
    result = digest(path, BY_KEY["cardiovascular"], days=7)
    assert result.count == 0 and result.scanned == 0


def test_all_three_directions_have_a_question_and_a_non_empty_published_list():
    for specialty in SPECIALTIES:
        assert specialty.question.endswith("？"), specialty.key
        assert len(specialty.words) >= 8, specialty.key
        assert specialty.rationale, specialty.key


def test_the_digest_runs_for_every_direction_at_once(tmp_path):
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(str(path))
    connection.execute(
        "CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, event_type TEXT, title TEXT,"
        " event_date TEXT, first_detected_at TEXT, source_id TEXT, importance REAL,"
        " confidence REAL, evidence_json TEXT)")
    connection.commit()
    connection.close()
    assert [item.specialty.key for item in digests(path, days=1)] == [s.key for s in SPECIALTIES]
