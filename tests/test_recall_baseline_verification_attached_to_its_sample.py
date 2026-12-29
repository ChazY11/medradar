"""The sample dates ARE the denominator, so the report has to carry what a primary source said about them.

`docs/radar/RECALL_BASELINE_V0_VERIFICATION.json` asked openFDA about every sample row and returned
**5 confirmed / 3 drifted / 2 unverifiable** (2026-12-22). `ge-carescape-2023` is **-261 days** from the nearest
primary record and `medtronic-hawkone-2024` is **-956**. `recall_baseline.py` then prints 「另一件事」 off that
hand-typed date - a verdict about **our coverage** resting on a date that disagrees with the regulator's own
record. Nothing on the line said so.

So the baseline report attaches the verification to each row, and four things here are load-bearing:

1. **A matching sha256 or nothing.** A verification written before the sample was edited is a statement about the
   **old** sample. Labelling today's rows with its verdicts would launder exactly the error this is meant to
   expose, so a mismatch attaches no verdicts and prints `已过期` instead of staying silent.
2. **No artifact is still a valid run** - the report behaves exactly as it did before, and does not print a
   verification line at all.
3. **An unreadable artifact is said out loud** (`unusable`), never silently dropped.
4. **The verdict is about the sample date, not about discovery** - the line says so, and a drifted date prints
   its drift and witness record id.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from tools.ops import recall_baseline
from tools.ops.recall_baseline import _sample_verification, main, run

_ROOT = Path(__file__).resolve().parents[1]
_SAMPLE_FILE = _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0.json"

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""


def _ledger(tmp_path: Path, observations: list[tuple]) -> Path:
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations)
    connection.commit()
    connection.close()
    return db


def _baseline(tmp_path: Path, events: list[dict], name: str = "baseline.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def _artifact(sample: Path, events: list[dict], **extra) -> dict:
    counts = {"events": len(events)}
    for name in ("confirmed", "drifted", "not_found", "unverifiable", "error"):
        counts[name] = sum(1 for row in events if row["verdict"] == name)
    artifact = {
        "schema": "medradar.recall_baseline_verification.v0",
        "checked_at": "2026-12-22T17:35:06Z",
        "sample": {"path": sample.name, "sha256": hashlib.sha256(sample.read_bytes()).hexdigest(),
                   "compiled_at": "2026-12-11", "events": len(events)},
        "same_event_days": 90,
        "what": "",
        "summary": counts,
        "events": events,
    }
    artifact.update(extra)
    return artifact


_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"]}
_MISS = {"id": "ge-carescape-2023", "date": "2023-09-01", "kind": "safety_event",
         "company_any": ["GE Healthcare"], "product_any": ["Carescape"]}

_OBSERVATION = ("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z")


# --- attach only while the artifact is about the sample on disk --------------------------------------------


def test_verdicts_attach_to_the_rows_they_were_written_about(tmp_path: Path):
    db = _ledger(tmp_path, [_OBSERVATION])
    baseline = _baseline(tmp_path, [_MASIMO, _MISS])
    (tmp_path / "baseline_VERIFICATION.json").write_text(json.dumps(_artifact(baseline, [
        {"id": "masimo-rad97-2024", "verdict": "confirmed", "drift_days": 0,
         "witness": {"record_id": "94170"}},
        {"id": "another-row-not-in-this-sample", "verdict": "drifted", "drift_days": -12,
         "witness": {"record_id": "1"}},
    ])), encoding="utf-8")

    report = run(str(db), str(baseline))

    assert report["sample_verification"]["artifact"].endswith("baseline_VERIFICATION.json")
    assert report["sample_verification"]["attached"] == 1
    assert report["sample_verification"]["counts"]["confirmed"] == 1
    assert report["results"][0]["verification"]["verdict"] == "confirmed"
    assert report["results"][0]["verification"]["record_id"] == "94170"
    # The second sample row has no verdict in the artifact: it must not borrow the neighbour's.
    assert report["results"][1]["verification"] is None


def test_a_stale_artifact_attaches_nothing_and_the_run_says_so(tmp_path: Path, capsys):
    """Edit the sample after the artifact was written: today's rows must not wear the old verdicts."""
    db = _ledger(tmp_path, [_OBSERVATION])
    baseline = _baseline(tmp_path, [_MASIMO])
    (tmp_path / "baseline_VERIFICATION.json").write_text(json.dumps(_artifact(baseline, [
        {"id": "masimo-rad97-2024", "verdict": "confirmed", "drift_days": 0,
         "witness": {"record_id": "94170"}},
    ])), encoding="utf-8")
    # The sample is edited: a new row added, the sha the artifact recorded no longer describes the file.
    _baseline(tmp_path, [_MASIMO, _MISS])

    report = run(str(db), str(baseline))

    assert report["sample_verification"]["stale"] is True
    assert report["sample_verification"]["attached"] == 0
    assert all(item["verification"] is None for item in report["results"])

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    printed = capsys.readouterr().out
    assert "已过期" in printed
    assert "一手来源 样本日期吻合" not in printed, "a stale verdict was printed as if it were current"


def test_no_artifact_keeps_the_report_exactly_as_it_was(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [_OBSERVATION])
    baseline = _baseline(tmp_path, [_MASIMO])

    report = run(str(db), str(baseline))

    assert report["sample_verification"]["artifact"] is None
    assert report["sample_verification"]["stale"] is False
    assert report["results"][0]["verification"] is None

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    assert "一手来源核验" not in capsys.readouterr().out


def test_an_unusable_artifact_is_reported_not_swallowed(tmp_path: Path):
    db = _ledger(tmp_path, [_OBSERVATION])
    baseline = _baseline(tmp_path, [_MASIMO])
    (tmp_path / "baseline_VERIFICATION.json").write_text("not json at all", encoding="utf-8")

    report = run(str(db), str(baseline))

    assert report["sample_verification"]["unusable"].startswith("JSONDecodeError")
    assert report["sample_verification"]["attached"] == 0
    assert report["results"][0]["verification"] is None


def test_a_non_object_artifact_is_unusable_rather_than_assumed(tmp_path: Path):
    db = _ledger(tmp_path, [_OBSERVATION])
    baseline = _baseline(tmp_path, [_MASIMO])
    (tmp_path / "baseline_VERIFICATION.json").write_text("[]", encoding="utf-8")

    report = run(str(db), str(baseline))

    assert "not an object" in report["sample_verification"]["unusable"]


def test_the_verification_path_can_be_pointed_elsewhere(tmp_path: Path):
    db = _ledger(tmp_path, [_OBSERVATION])
    baseline = _baseline(tmp_path, [_MASIMO])
    elsewhere = tmp_path / "elsewhere.json"
    elsewhere.write_text(json.dumps(_artifact(baseline, [
        {"id": "masimo-rad97-2024", "verdict": "drifted", "drift_days": -33,
         "witness": {"record_id": "7"}},
    ])), encoding="utf-8")

    report = run(str(db), str(baseline), str(elsewhere))

    assert report["results"][0]["verification"]["drift_days"] == -33


# --- what the line prints ----------------------------------------------------------------------------------


def test_a_drifted_sample_date_prints_its_drift_and_witness(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [_OBSERVATION])
    baseline = _baseline(tmp_path, [_MASIMO])
    (tmp_path / "baseline_VERIFICATION.json").write_text(json.dumps(_artifact(baseline, [
        {"id": "masimo-rad97-2024", "verdict": "drifted", "drift_days": -261,
         "witness": {"record_id": "90242"}},
    ])), encoding="utf-8")

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    printed = capsys.readouterr().out

    assert "样本日期漂移 -261 天" in printed
    assert "90242" in printed, "a drift with no witness record id is a claim, not an observation"
    assert "判定只关于**样本日期**" in printed, "the verdict is about the date, not about discovery"


def test_the_committed_artifact_is_what_gets_attached_to_the_committed_sample():
    """End to end on the real files: 10 rows, 5 confirmed / 3 drifted / 2 unverifiable, sha still matching."""
    verification = _sample_verification(str(_SAMPLE_FILE))

    assert verification["stale"] is False
    assert verification["counts"] == {"events": 10, "confirmed": 5, "drifted": 3, "not_found": 0,
                                      "unverifiable": 2, "error": 0}
    assert len(verification["verdicts"]) == 10
    assert verification["verdicts"]["ge-carescape-2023"]["drift_days"] == -261
    assert verification["verdicts"]["ge-carescape-2023"]["record_id"] == "90242"
    assert verification["verdicts"]["medtronic-hawkone-2024"]["drift_days"] == -956
    assert verification["verdicts"]["bsx-axonics-2024"]["verdict"] == "unverifiable"


def test_the_default_artifact_path_is_the_sample_s_own_sibling():
    """The statement and the file it is about travel together; the default is derived, not hard-coded."""
    sibling = Path(_SAMPLE_FILE).with_name(Path(_SAMPLE_FILE).stem + recall_baseline.VERIFICATION_SUFFIX)

    assert sibling.name == "RECALL_BASELINE_V0_VERIFICATION.json"
    assert sibling.is_file()
