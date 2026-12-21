"""The discovery rate is also judged on the **witness record's own date**, not only on the sample's hand-typed date.

`discovery_rate` compares a hit's world date with the sample row's own `date`; the date verification product
(`docs/radar/RECALL_BASELINE_V0_VERIFICATION.json`) then checks that hand-typed date against a primary source and
records a **witness** row whose own date (`witness.date`) is the date a primary source actually printed.
`discovery_rate_witness_dates` re-asks 「那条一手记录我们看到了没有」 against that printed date, with its own
denominator.

Three behaviours are load-bearing and each fails silently without a test:

1. **Drifted rows stay in the witness denominator.** Their hand-typed date is wrong, but the witness record and
   its date exist - that is the whole point of judging on the primary date. `unverifiable` rows (no witness)
   leave it. On the shipped sample the denominator is **8/10** (two acquisitions have no openFDA witness).
2. **A hit can be a miss on the hand-typed date and a hit on the witness date** (HawkOne: sample says 2024-09-01,
   the primary record says 2022-01-19). The witness rate is not the headline rate with rows removed.
3. **A stale or missing artifact carries no witness dates** (`discovery_rate_witness_dates: null`), and a
   hand-edited non-object `witness` is ignored rather than raising.

The three fractions (`1/10`, `1/5`, `1/8`) answer three different questions and are printed with their own
denominators so none can be quoted as another.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import main, run, search

_ROOT = Path(__file__).resolve().parents[1]
_SAMPLE = _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0.json"
_ARTIFACT = _ROOT / "docs" / "radar" / "RECALL_BASELINE_V0_VERIFICATION.json"

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""

_HAWKONE = {"id": "medtronic-hawkone-2024", "date": "2024-09-01", "kind": "safety_event",
            "company_any": ["Medtronic"], "product_any": ["HawkOne"],
            "what": "Medtronic HawkOne 斑块旋切系统召回"}
_AXONICS = {"id": "bsx-axonics-2024", "date": "2024-01-08", "kind": "acquisition",
            "company_any": ["Boston Scientific"], "product_any": ["Axonics"],
            "what": "波士顿科学收购 Axonics"}


def _ledger(tmp_path: Path, observations: list[tuple] | None = None) -> Path:
    db = tmp_path / "radar.db"
    if db.exists():  # run() then the CLI in one test share one ledger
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
    path = sample.with_name(sample.stem + "_VERIFICATION.json")
    recorded = sha or hashlib.sha256(sample.read_bytes()).hexdigest()
    path.write_text(json.dumps({"schema": "medradar.recall_baseline_verification.v0",
                                "checked_at": checked_at,
                                "sample": {"sha256": recorded},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def _verdict(event_id: str, verdict: str, *, witness_date: str | None = None,
             drift: int | None = None, witness: object = "default") -> dict:
    """One verification row. `witness` defaults to a dict with `date` when a witness date is given."""
    if witness == "default":
        witness = {"date": witness_date, "record_id": "R-1", "text": "a device"} if witness_date else None
    return {"id": event_id, "verdict": verdict, "drift_days": drift, "sample_date": "2024-09-01",
            "witness": witness}


def test_drifted_row_is_a_miss_on_the_typed_date_and_a_hit_on_the_witness_date(tmp_path: Path):
    """HawkOne's hand-typed date is in 2024; the witness record is dated 2022-01-19. Only the witness date sees it."""
    db = _ledger(tmp_path, [
        ("obs-1", "openfda_recall", "Medtronic HawkOne recall",
         "2022-01-22T00:00:00Z", "2022-01-20T00:00:00Z", None),
        ("obs-2", "openfda_recall", "Boston Scientific Axonics recall",
         "2024-01-10T00:00:00Z", "2024-01-09T00:00:00Z", None),
    ])
    sample = _sample(tmp_path, [_HAWKONE, _AXONICS])
    _sidecar(sample, [_verdict("medtronic-hawkone-2024", "drifted", witness_date="2022-01-19", drift=-956),
                      _verdict("bsx-axonics-2024", "unverifiable")])

    report = run(str(db), str(sample))

    # Headline: the Axonics hit is the same event on its hand-typed date; HawkOne is ~955 days away from 2024-09-01.
    assert report["events_rated"] == 2
    assert report["same_event"] == 1
    assert report["discovery_rate"] == 0.5
    # Confirmed only: no row was confirmed, so that denominator is empty.
    assert report["confirmed_dates_rated"] == 0
    assert report["discovery_rate_confirmed_dates"] is None
    # Witness dates: the drifted HawkOne row stays (its witness record exists), the unverifiable Axonics row leaves.
    assert report["witness_dates_rated"] == 1
    assert report["witness_dates_same_event"] == 1
    assert report["discovery_rate_witness_dates"] == 1.0


def test_the_shipped_sample_prints_all_three_fractions_with_their_own_denominators(tmp_path: Path, capsys):
    """Empty ledger: 0/10, 0/5, 0/8. The witness denominator is 8 because two acquisitions have no witness."""
    assert main(["--db", str(_ledger(tmp_path)), "--baseline", str(_SAMPLE)]) == 0
    out = capsys.readouterr().out

    assert "同事件发现 0/10 (0.0%)" in out
    assert "同事件发现·只算一手来源 confirmed 的日期 0/5 (0.0%)" in out
    assert "同事件发现·只算一手来源见证记录的日期 0/8 (0.0%)" in out
    assert out.index("同事件发现·只算一手来源 confirmed 的日期") < out.index(
        "同事件发现·只算一手来源见证记录的日期")


def test_the_shipped_sample_has_the_witness_denominator_in_its_json(tmp_path: Path):
    report = run(str(_ledger(tmp_path)), str(_SAMPLE))
    artifact = json.loads(_ARTIFACT.read_text(encoding="utf-8"))
    with_witness = [event for event in artifact["events"]
                    if isinstance(event.get("witness"), dict) and event["witness"].get("date")]

    assert len(with_witness) == 8, "two shipped rows are unverifiable and carry no witness record"
    assert report["witness_dates_rated"] == len(with_witness)
    assert report["witness_dates_same_event"] == 0
    assert report["discovery_rate_witness_dates"] == 0.0


def test_a_masimo_hit_is_one_over_ten_one_over_five_and_one_over_eight(tmp_path: Path, capsys):
    """The Masimo witness date is 2024-04-12; a hit at 2024-04-20 agrees with both the typed and the witness date."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-04-25T00:00:00Z", "2024-04-20T00:00:00Z", None)])

    report = run(str(db), str(_SAMPLE))
    assert report["discovery_rate"] == 0.1
    assert report["discovery_rate_confirmed_dates"] == 0.2
    assert report["witness_dates_rated"] == 8
    assert report["witness_dates_same_event"] == 1
    assert report["discovery_rate_witness_dates"] == 0.125

    assert main(["--db", str(db), "--baseline", str(_SAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "同事件发现 1/10 (10.0%)" in out
    assert "同事件发现·只算一手来源 confirmed 的日期 1/5 (20.0%)" in out
    assert "同事件发现·只算一手来源见证记录的日期 1/8 (12.5%)" in out


def test_a_stale_artifact_empties_the_witness_denominator(tmp_path: Path, capsys):
    sample = _sample(tmp_path, [_HAWKONE])
    _sidecar(sample, [_verdict("medtronic-hawkone-2024", "drifted", witness_date="2022-01-19", drift=-956)],
             sha="0" * 64)

    report = run(str(_ledger(tmp_path)), str(sample))
    assert report["witness_dates_rated"] == 0
    assert report["witness_dates_same_event"] == 0
    assert report["discovery_rate_witness_dates"] is None, "stale witness dates are not applied to the new sample"

    assert main(["--db", str(_ledger(tmp_path)), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "日期核验（一手来源）已过期" in out
    assert "同事件发现·只算一手来源" not in out


def test_a_missing_artifact_has_no_witness_denominator(tmp_path: Path, capsys):
    sample = _sample(tmp_path, [_HAWKONE])

    report = run(str(_ledger(tmp_path)), str(sample))
    assert report["witness_dates_rated"] == 0
    assert report["discovery_rate_witness_dates"] is None

    assert main(["--db", str(_ledger(tmp_path)), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "日期核验（一手来源）不可用" in out
    assert "同事件发现·只算一手来源" not in out


def test_a_witness_that_is_not_an_object_is_ignored_not_a_traceback(tmp_path: Path):
    """A hand-edited artifact can put anything under `witness`; it must not end the run."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Medtronic HawkOne recall",
                             "2022-01-22T00:00:00Z", "2022-01-20T00:00:00Z", None)])
    sample = _sample(tmp_path, [_HAWKONE])
    _sidecar(sample, [_verdict("medtronic-hawkone-2024", "drifted", witness="94170 · a bare string", drift=-956)])

    report = run(str(db), str(sample))
    assert report["witness_dates_rated"] == 0
    assert report["discovery_rate_witness_dates"] is None
    row = next(item for item in report["results"] if item["id"] == "medtronic-hawkone-2024")
    assert row["witness_date"] is None and row["witness_same_event"] is None


def test_a_row_with_unsearchable_words_leaves_the_witness_denominator(tmp_path: Path):
    """A row that cannot be searched is neither a hit nor a miss, witness date or not."""
    broken = dict(_HAWKONE, id="broken-words", product_any=[])
    sample = _sample(tmp_path, [_HAWKONE, broken])
    _sidecar(sample, [_verdict("medtronic-hawkone-2024", "drifted", witness_date="2022-01-19", drift=-956),
                      _verdict("broken-words", "drifted", witness_date="2022-01-19", drift=-956)])

    report = run(str(_ledger(tmp_path)), str(sample))
    assert report["witness_dates_rated"] == 1
    assert report["witness_dates_same_event"] == 0
    assert report["discovery_rate_witness_dates"] == 0.0


def test_search_reports_a_miss_against_the_witness_date_as_false_not_null(tmp_path: Path):
    """No candidate at all: a witness date exists, so `witness_same_event` is a real False, not null."""
    db = _ledger(tmp_path)
    connection = sqlite3.connect(db)
    connection.row_factory = sqlite3.Row
    try:
        with_witness = search(connection, _HAWKONE, witness_date="2022-01-19")
        without_witness = search(connection, _HAWKONE)
    finally:
        connection.close()

    assert with_witness["witness_date"] == "2022-01-19"
    assert with_witness["witness_same_event"] is False
    assert without_witness["witness_date"] is None
    assert without_witness["witness_same_event"] is None
