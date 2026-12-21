"""`discovery_rate` is judged against hand-typed dates; the run has to say how many of them were checked.

`tools/ops/recall_baseline.py` decides 「是不是同一件事」 by comparing a hit's world date with the sample row's
**own** `date`. Those ten dates are the denominator of the founder's metric, and they are grade C: 5/10 confirmed
against a primary source, 3 drifted by hundreds of days (`docs/radar/RECALL_BASELINE_V0_VERIFICATION.json`,
`docs/radar/RECALL_BASELINE_V0_RESULT.md` §五). Before this, 「同事件发现 1/10」 printed identically whether every
date had been confirmed or none had, so the number could be quoted without the one fact that says how far to
trust it.

Five behaviours are load-bearing and each fails silently without a test:

1. **The grade travels with the report.** `date_verification.confirmed_of_rated` and the per-verdict counts are
   in the JSON, and the CLI prints them on the line under the discovery rate.
2. **A stale artifact is not applied.** The artifact records the sha256 of the sample it verified; verdicts about
   a different file leave every row unverified rather than lending the old confirmation to a new denominator.
3. **A missing or corrupt artifact is a stated reason, not a traceback** — and the run then has no confirmation.
4. **A rated row the artifact never listed is `absent`, not confirmed** — a row added after verification ran must
   not silently shrink the confirmed column.
5. **Only rated rows are in the confirmed denominator.** The two denominators (`events_rated` and the date
   verification's `rated`) have to be the same rows, or the grade describes a different set than the rate.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import main, run

_ROOT = Path(__file__).resolve().parents[1]
_SAMPLE = _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0.json"
_ARTIFACT = _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0_VERIFICATION.json"
_VERDICTS = ("confirmed", "drifted", "not_found", "unverifiable", "error", "absent")

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""

_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回/安全通告"}
_GETINGE = {"id": "getinge-hamilton-2024", "date": "2024-02-01", "kind": "safety_event",
            "company_any": ["Getinge"], "product_any": ["HAMILTON"],
            "what": "Getinge HAMILTON 呼吸机召回"}


def _ledger(tmp_path: Path, observations: list[tuple] | None = None) -> Path:
    db = tmp_path / "radar.db"
    if db.exists():  # called twice in one test (run, then the CLI): one ledger, not "table already exists"
        return db
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations or [])
    connection.commit()
    connection.close()
    return db


def _sample(tmp_path: Path, events: list[dict], name: str = "sample.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def _sidecar(sample: Path, events: list[dict], *, sha: str | None = None,
             checked_at: str = "2026-12-21T00:00:00Z") -> Path:
    """The verification artifact next to `sample`, recording `sample`'s sha256 (or an older one, when stale)."""
    path = sample.with_name(sample.stem + "_VERIFICATION.json")
    recorded = sha or hashlib.sha256(sample.read_bytes()).hexdigest()
    path.write_text(json.dumps({"schema": "medradar.recall_baseline_verification.v0",
                                "checked_at": checked_at,
                                "sample": {"sha256": recorded},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def _verdict(event_id: str, verdict: str, drift: int | None = None) -> dict:
    return {"id": event_id, "verdict": verdict, "drift_days": drift, "sample_date": "2024-05-01"}


def test_the_shipped_run_reports_the_grade_of_its_own_denominator(tmp_path: Path):
    """The one number the document needed: 5 of the 10 dates that decide `discovery_rate` were confirmed."""
    artifact = json.loads(_ARTIFACT.read_text(encoding="utf-8"))
    report = run(str(_ledger(tmp_path)), str(_SAMPLE))
    check = report["date_verification"]

    assert check["available"] is True and check["stale"] is False
    assert check["rated"] == report["events_rated"] == artifact["summary"]["events"] == 10
    assert check["confirmed_of_rated"] == artifact["summary"]["confirmed"] == 5
    for verdict in ("confirmed", "drifted", "not_found", "unverifiable", "error"):
        assert check["counts"][verdict] == artifact["summary"][verdict], verdict
    assert check["counts"]["absent"] == 0, "the artifact lists every row of the shipped sample"

    by_id = {event["id"]: event["verdict"] for event in artifact["events"]}
    for item in report["results"]:
        assert item["sample_date_verdict"] == by_id[item["id"]], item["id"]


def test_the_cli_prints_the_grade_under_the_discovery_rate(tmp_path: Path, capsys):
    assert main(["--db", str(_ledger(tmp_path)), "--baseline", str(_SAMPLE)]) == 0
    out = capsys.readouterr().out

    assert "同事件发现 0/10 (0.0%)" in out, "an empty ledger finds nothing; the grade is still printed"
    assert "日期核验（一手来源）5/10 confirmed" in out
    assert "confirmed 5 · drifted 3 · not_found 0 · unverifiable 2 · error 0 · absent 0" in out
    assert out.index("同事件发现") < out.index("日期核验"), "the grade sits with the number it qualifies"


def test_a_sample_edited_after_verification_is_stale_and_its_verdicts_are_not_applied(tmp_path: Path):
    """Verdicts about the **old** file say nothing about this denominator - so the run has none, not the wrong ones."""
    original = _SAMPLE.read_bytes()
    sample = tmp_path / "sample.json"
    sample.write_bytes(original.replace(b'"2024-05-01"', b'"2024-05-02"'))
    assert sample.read_bytes() != original, "the edit has to change the file, or the sha check proves nothing"
    artifact = json.loads(_ARTIFACT.read_text(encoding="utf-8"))
    _sidecar(sample, artifact["events"], sha=hashlib.sha256(original).hexdigest())

    check = run(str(_ledger(tmp_path)), str(sample))["date_verification"]
    assert check["available"] is True
    assert check["stale"] is True
    assert check["confirmed_of_rated"] == 0
    assert set(check["counts"].values()) == {0}, "no verdict of the old sample leaks onto the new one"
    assert check["reason"].startswith("the verification verified a different sample file")
    assert "re-run tools/ops/recall_baseline_verify.py" in check["reason"]


def test_a_stale_artifact_leaves_every_row_unverified(tmp_path: Path):
    sample = _sample(tmp_path, [_MASIMO])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "confirmed", 0)], sha="0" * 64)

    report = run(str(_ledger(tmp_path)), str(sample))
    assert report["results"][0]["sample_date_verdict"] is None
    assert report["results"][0]["sample_date_drift_days"] is None


def test_no_verification_file_is_a_stated_reason_not_a_confirmation(tmp_path: Path, capsys):
    sample = _sample(tmp_path, [_MASIMO])
    report = run(str(_ledger(tmp_path)), str(sample))
    check = report["date_verification"]

    assert check["available"] is False and check["stale"] is False
    assert "sample_VERIFICATION.json" in check["reason"]
    assert check["confirmed_of_rated"] == 0
    assert set(check["counts"].values()) == {0}
    assert report["results"][0]["sample_date_verdict"] is None

    assert main(["--db", str(_ledger(tmp_path)), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "日期核验（一手来源）不可用" in out
    assert "**没有**经一手来源核过" in out


def test_a_corrupt_artifact_is_a_reason_not_a_traceback(tmp_path: Path):
    sample = _sample(tmp_path, [_MASIMO])
    sample.with_name("sample_VERIFICATION.json").write_text("{not json", encoding="utf-8")

    check = run(str(_ledger(tmp_path)), str(sample))["date_verification"]
    assert check["available"] is False
    assert "could not be read" in check["reason"]
    assert check["confirmed_of_rated"] == 0


def test_a_rated_row_the_artifact_never_listed_is_absent_not_confirmed(tmp_path: Path):
    """A row added after the verification ran is unverified; counting it as confirmed would inflate the grade."""
    sample = _sample(tmp_path, [_MASIMO, _GETINGE])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "confirmed", 0)])

    report = run(str(_ledger(tmp_path)), str(sample))
    check = report["date_verification"]
    assert check["rated"] == 2
    assert check["counts"]["confirmed"] == 1
    assert check["counts"]["absent"] == 1
    assert check["confirmed_of_rated"] == 1, "1 of 2 rated rows confirmed, not 1 of 1"
    verdicts = {item["id"]: item["sample_date_verdict"] for item in report["results"]}
    assert verdicts == {"masimo-rad97-2024": "confirmed", "getinge-hamilton-2024": None}


def test_an_unrecognised_verdict_is_counted_as_absent_not_as_a_new_column(tmp_path: Path):
    sample = _sample(tmp_path, [_MASIMO])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "probably_fine")])

    check = run(str(_ledger(tmp_path)), str(sample))["date_verification"]
    assert set(check["counts"]) == set(_VERDICTS)
    assert check["counts"]["absent"] == 1
    assert check["confirmed_of_rated"] == 0


def test_only_rated_rows_enter_the_confirmed_denominator(tmp_path: Path):
    """The grade has to describe the same rows as `events_rated`, or it qualifies a different set."""
    broken = dict(_MASIMO, id="broken-date", date="not-a-date")
    sample = _sample(tmp_path, [_MASIMO, broken])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "confirmed", 0),
                      _verdict("broken-date", "confirmed", 0)])

    report = run(str(_ledger(tmp_path)), str(sample))
    check = report["date_verification"]
    assert report["events_rated"] == 1, "the malformed-date row leaves the discovery-rate denominator"
    assert check["rated"] == report["events_rated"]
    assert check["confirmed_of_rated"] == 1
    assert check["counts"]["confirmed"] == 1, "an unrated row is not in the confirmed count either"


def test_a_real_ledger_row_confirms_the_sample_and_the_grade_are_reported_together(tmp_path: Path, capsys):
    """End to end: one dated hit inside the window, one confirmed date - both numbers on the same screen."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-20T00:00:00Z", "2024-04-20T00:00:00Z", None)])
    sample = _sample(tmp_path, [_MASIMO])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "confirmed", -19)])

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "同事件发现 1/1 (100.0%)" in out
    assert "日期核验（一手来源）1/1 confirmed" in out
    assert "核于 2026-12-21T00:00:00Z" in out
