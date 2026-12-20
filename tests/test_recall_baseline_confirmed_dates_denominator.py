"""The discovery rate is judged on hand-typed dates; the run also prints it on the dates a primary source confirmed.

`discovery_rate` compares a hit's world date with the sample row's **own** `date`. Only 5 of the shipped sample's
10 dates were confirmed against a primary source (`docs/radar/RECALL_BASELINE_V0_VERIFICATION.json`), 3 drifted
by hundreds of days, 2 were unverifiable. So `1/10` is a rate over a denominator that includes dates a primary
record does not carry.

The instrument now computes the **same** rate again over only the `confirmed` rows, printed with its own
denominator (`同事件发现·只算一手来源 confirmed 的日期 X/5`), so neither fraction can be quoted as the other.
Four behaviours are load-bearing and each fails silently without a test:

1. **Only `confirmed` rows enter the second denominator.** `drifted` / `unverifiable` / `not_found` / `absent` /
   `error` rows leave it, even when the headline counts them as a same-event hit.
2. **The two rates are printed separately, each with its own denominator** — on the shipped sample with a Masimo
   hit that is `1/10 (10.0%)` beside `1/5 (20.0%)`.
3. **A stale or missing artifact empties the confirmed denominator** (`discovery_rate_confirmed_dates: null`)
   instead of lending the old verdicts to a new sample.
4. **Drifted rows are named with their signed drift** (and a missing drift is named, not printed as `0 天`), so
   the reader sees which sample dates a primary source contradicts.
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
_ABBOTT = {"id": "abbott-heartmate3-2024", "date": "2024-03-01", "kind": "safety_event",
           "company_any": ["Abbott"], "product_any": ["HeartMate"],
           "what": "Abbott HeartMate 3 召回"}
_BSX = {"id": "bsx-axonics-2024", "date": "2024-01-08", "kind": "acquisition",
        "company_any": ["Boston Scientific"], "product_any": ["Axonics"],
        "what": "波士顿科学收购 Axonics"}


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
    path = sample.with_name(sample.stem + "_VERIFICATION.json")
    recorded = sha or hashlib.sha256(sample.read_bytes()).hexdigest()
    path.write_text(json.dumps({"schema": "medradar.recall_baseline_verification.v0",
                                "checked_at": checked_at,
                                "sample": {"sha256": recorded},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def _verdict(event_id: str, verdict: str, drift: int | None = None) -> dict:
    return {"id": event_id, "verdict": verdict, "drift_days": drift, "sample_date": "2024-05-01"}


def test_only_confirmed_rows_enter_the_confirmed_denominator(tmp_path: Path):
    """A drifted row can be a same-event hit on the headline denominator and still leave the confirmed one."""
    db = _ledger(tmp_path, [
        ("obs-1", "openfda_recall", "Masimo Rad-97 recall",
         "2024-04-25T00:00:00Z", "2024-04-20T00:00:00Z", None),
        ("obs-2", "openfda_recall", "Getinge HAMILTON recall",
         "2024-05-20T00:00:00Z", "2024-02-10T00:00:00Z", None),
    ])
    sample = _sample(tmp_path, [_MASIMO, _GETINGE, _ABBOTT, _BSX])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "confirmed", -19),
                      _verdict("getinge-hamilton-2024", "drifted", 104),
                      _verdict("abbott-heartmate3-2024", "confirmed", 0),
                      _verdict("bsx-axonics-2024", "unverifiable")])

    report = run(str(db), str(sample))

    assert report["same_event"] == 2 and report["events_rated"] == 4
    assert report["discovery_rate"] == 0.5, "headline denominator keeps all four hand-typed dates"
    assert report["confirmed_dates_rated"] == 2, "only masimo + abbott were confirmed"
    assert report["confirmed_dates_same_event"] == 1, "abbott had no hit; getinge's drifted date is excluded"
    assert report["discovery_rate_confirmed_dates"] == 0.5
    assert report["date_verification"]["confirmed_of_rated"] == 2


def test_a_confirmed_verdict_does_not_pull_an_unrated_row_into_the_denominator(tmp_path: Path):
    """A row whose word lists cannot be searched leaves both denominators, even when its date is confirmed."""
    broken = dict(_MASIMO, id="broken-words", product_any=[])
    sample = _sample(tmp_path, [_GETINGE, broken])
    _sidecar(sample, [_verdict("getinge-hamilton-2024", "confirmed", 0),
                      _verdict("broken-words", "confirmed", 0)])

    report = run(str(_ledger(tmp_path)), str(sample))
    assert report["events_rated"] == 1
    assert report["confirmed_dates_rated"] == 1, "the unsearchable row is not in the confirmed denominator"
    assert report["date_verification"]["confirmed_of_rated"] == 1


def test_the_shipped_sample_prints_the_confirmed_rate_beside_the_headline(tmp_path: Path, capsys):
    """The shipped sample on an empty ledger: 0/10 beside 0/5, and the three drifted rows named."""
    assert main(["--db", str(_ledger(tmp_path)), "--baseline", str(_SAMPLE)]) == 0
    out = capsys.readouterr().out

    artifact = json.loads(_ARTIFACT.read_text(encoding="utf-8"))
    assert "同事件发现 0/10 (0.0%)" in out
    assert "同事件发现·只算一手来源 confirmed 的日期 0/5 (0.0%)" in out
    assert out.index("日期核验（一手来源）5/10 confirmed") < out.index("同事件发现·只算一手来源")
    assert "样本日期与一手来源不符 3 条" in out
    drifted = {event["id"]: event["drift_days"] for event in artifact["events"]
               if event["verdict"] == "drifted"}
    for event_id, drift in drifted.items():
        assert f"{event_id} {drift:+d} 天" in out, f"{event_id} should print its signed drift"


def test_the_shipped_sample_has_the_confirmed_denominator_in_its_json(tmp_path: Path):
    report = run(str(_ledger(tmp_path)), str(_SAMPLE))
    artifact = json.loads(_ARTIFACT.read_text(encoding="utf-8"))
    drifted = {event["id"]: event["drift_days"] for event in artifact["events"]
               if event["verdict"] == "drifted"}

    assert report["confirmed_dates_rated"] == artifact["summary"]["confirmed"] == 5
    assert report["confirmed_dates_same_event"] == 0
    assert report["discovery_rate_confirmed_dates"] == 0.0
    assert {row["id"]: row["drift_days"] for row in report["sample_date_drifted"]} == drifted


def test_a_masimo_hit_is_one_over_ten_and_one_over_five(tmp_path: Path, capsys):
    """The two fractions are not interchangeable: the one same-event row is one of the five confirmed dates."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-04-25T00:00:00Z", "2024-04-20T00:00:00Z", None)])

    report = run(str(db), str(_SAMPLE))
    assert report["same_event"] == 1 and report["events_rated"] == 10
    assert report["discovery_rate"] == 0.1
    assert report["confirmed_dates_rated"] == 5
    assert report["confirmed_dates_same_event"] == 1
    assert report["discovery_rate_confirmed_dates"] == 0.2

    assert main(["--db", str(db), "--baseline", str(_SAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "同事件发现 1/10 (10.0%)" in out
    assert "同事件发现·只算一手来源 confirmed 的日期 1/5 (20.0%)" in out


def test_a_stale_artifact_empties_the_confirmed_denominator(tmp_path: Path, capsys):
    sample = _sample(tmp_path, [_MASIMO])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "confirmed", 0)], sha="0" * 64)

    report = run(str(_ledger(tmp_path)), str(sample))
    assert report["confirmed_dates_rated"] == 0
    assert report["confirmed_dates_same_event"] == 0
    assert report["discovery_rate_confirmed_dates"] is None, "stale verdicts are not applied to the new sample"
    assert report["sample_date_drifted"] == []

    assert main(["--db", str(_ledger(tmp_path)), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "日期核验（一手来源）已过期" in out
    assert "同事件发现·只算一手来源" not in out, "no confirmed denominator to print when the artifact is stale"


def test_a_missing_artifact_has_no_confirmed_denominator(tmp_path: Path, capsys):
    sample = _sample(tmp_path, [_MASIMO])

    report = run(str(_ledger(tmp_path)), str(sample))
    assert report["confirmed_dates_rated"] == 0
    assert report["discovery_rate_confirmed_dates"] is None

    assert main(["--db", str(_ledger(tmp_path)), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "日期核验（一手来源）不可用" in out
    assert "同事件发现·只算一手来源" not in out


def test_a_drift_with_no_day_count_is_named_not_printed_as_zero(tmp_path: Path, capsys):
    """`0 天` would read as "it matched"; a missing drift has to say so."""
    sample = _sample(tmp_path, [_GETINGE])
    _sidecar(sample, [_verdict("getinge-hamilton-2024", "drifted", None)])

    report = run(str(_ledger(tmp_path)), str(sample))
    assert report["sample_date_drifted"] == [{"id": "getinge-hamilton-2024", "drift_days": None}]

    assert main(["--db", str(_ledger(tmp_path)), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "getinge-hamilton-2024 天数未记" in out
    assert "getinge-hamilton-2024 0 天" not in out
