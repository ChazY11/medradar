"""The witness-date numerator carries its own latency median, on its own rows.

`latency_median_days` is computed over the rows the **sample's hand-typed date** called the same event, while
`discovery_rate_witness_dates` counts a different set of rows (HawkOne is in the witness set and not in the
headline one). Their latencies only appeared one by one on the `↑ 一手见证日期 …` line, so the question
「一手来源那天打印的那些记录，我们是多久看到的」 had no number to answer it - the reader had to read the listing.

Three behaviours are load-bearing:

1. The median takes the **witness row's own** latency (`witness_best`), never the headline row's. On the
   synthetic HawkOne ledger the headline row is the 2025 recall (1.0 天) and the witness row is the 2022 one
   (2.0 天); the witness median is 2.0, not 1.0.
2. A witness row whose observation precedes its own publication date has no number (`_latency_of` names the
   clash), leaves the median, and is counted in `witness_latency_inconsistent` and printed - the same rule the
   headline latency uses, not a second one.
3. No verification artifact (or an artifact with no dated witness) means no witness latency at all, and the
   CLI prints no witness latency line.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import main, run

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""

_HAWKONE = {"id": "medtronic-hawkone-2024", "date": "2024-09-01", "kind": "safety_event",
            "company_any": ["Medtronic"], "product_any": ["HawkOne"],
            "what": "Medtronic HawkOne 斑块旋切系统召回"}
_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回"}

_TITLE = "Medtronic HawkOne recall"
# The witness-date hit (2022-01-19 ± 90 天) observed two days after publication: 2.0 天.
_WITNESS_HIT = ("w-2022", "openfda_recall", _TITLE,
                "2022-01-22T00:00:00Z", "2022-01-20T00:00:00Z", "2022-01-20T00:00:00Z")
# Nearer the **sample's** hand-typed 2024-09-01: the headline row, 1.0 天.
_OTHER_EVENT = ("w-2025", "openfda_recall", _TITLE,
                "2025-06-04T00:00:00Z", "2025-06-03T00:00:00Z", "2025-06-03T00:00:00Z")


def _ledger(tmp_path: Path, observations: list[tuple]) -> Path:
    db = tmp_path / "radar.db"
    if db.exists():  # run() then the CLI in one test share one ledger
        return db
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations)
    connection.commit()
    connection.close()
    return db


def _sample(tmp_path: Path, events: list[dict]) -> Path:
    path = tmp_path / "sample.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def _sidecar(sample: Path, events: list[dict]) -> Path:
    path = sample.with_name(sample.stem + "_VERIFICATION.json")
    path.write_text(json.dumps({"schema": "medradar.recall_baseline_verification.v0",
                                "checked_at": "2026-12-21T00:00:00Z",
                                "sample": {"sha256": hashlib.sha256(sample.read_bytes()).hexdigest()},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def _verdict(event_id: str, witness_date: str, *, drift: int = -956) -> dict:
    return {"id": event_id, "verdict": "drifted", "drift_days": drift,
            "sample_date": "2024-09-01",
            "witness": {"date": witness_date, "record_id": "R-1", "text": "a device"}}


def test_the_witness_median_uses_the_witness_row_not_the_headline_row(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [_WITNESS_HIT, _OTHER_EVENT])
    sample = _sample(tmp_path, [_HAWKONE])
    _sidecar(sample, [_verdict("medtronic-hawkone-2024", "2022-01-19")])

    report = run(str(db), str(sample))

    # Headline: the hand-typed date calls the 2025 recall another event, so it has no latency at all.
    assert report["latency_n"] == 0
    assert report["latency_median_days"] is None
    # Witness: the 2022 row, observed two days after its own publication date.
    assert report["witness_latency_n"] == 1
    assert report["witness_latency_median_days"] == 2.0
    assert report["witness_latency_inconsistent"] == 0

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "同事件时延·一手见证日期命中的行 2.0 天（1 条可计）" in out
    # The witness latency line sits with the fraction whose numerator it summarises, not below the listing.
    assert out.index("同事件发现·只算一手来源见证记录的日期") < out.index(
        "同事件时延·一手见证日期命中的行")
    assert "时延 未核" not in out


def test_two_witness_hits_take_the_median_of_their_own_rows(tmp_path: Path, capsys):
    """Each witness row carries its own clock: 2.0 天 (HawkOne, 2022) and 5.0 天 (Masimo, 2024) → 3.5 天."""
    db = _ledger(tmp_path, [
        _WITNESS_HIT,
        _OTHER_EVENT,
        ("m-1", "openfda_recall", "Masimo Rad-97 recall",
         "2024-04-17T00:00:00Z", "2024-04-12T00:00:00Z", "2024-04-12T00:00:00Z"),
    ])
    sample = _sample(tmp_path, [_HAWKONE, _MASIMO])
    _sidecar(sample, [_verdict("medtronic-hawkone-2024", "2022-01-19"),
                      _verdict("masimo-rad97-2024", "2024-04-12", drift=-19)])

    report = run(str(db), str(sample))

    assert report["witness_dates_same_event"] == 2
    assert report["witness_latency_n"] == 2
    assert report["witness_latency_median_days"] == 3.5

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "同事件时延·一手见证日期命中的行 3.5 天（2 条可计）" in out


def test_a_witness_row_whose_observation_precedes_publication_enters_no_median(tmp_path: Path, capsys):
    contradicting = ("w-clash", "openfda_recall", _TITLE,
                     "2022-01-10T00:00:00Z", "2022-01-20T00:00:00Z", "2022-01-20T00:00:00Z")
    db = _ledger(tmp_path, [contradicting, _OTHER_EVENT])
    sample = _sample(tmp_path, [_HAWKONE])
    _sidecar(sample, [_verdict("medtronic-hawkone-2024", "2022-01-19")])

    report = run(str(db), str(sample))

    assert report["witness_dates_same_event"] == 1
    assert report["witness_latency_n"] == 0
    assert report["witness_latency_median_days"] is None
    assert report["witness_latency_inconsistent"] == 1

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "同事件时延·一手见证日期命中的行 —（0 条可计）" in out
    assert "时延 未核 1 条（一手见证日期命中的行）" in out
    assert "同事件时延·一手见证日期命中的行 -" not in out


def test_no_witness_artifact_means_no_witness_latency_and_no_line(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [_WITNESS_HIT, _OTHER_EVENT])
    sample = _sample(tmp_path, [_HAWKONE])

    report = run(str(db), str(sample))

    assert report["witness_dates_rated"] == 0
    assert report["witness_latency_n"] == 0
    assert report["witness_latency_median_days"] is None
    assert report["witness_latency_inconsistent"] == 0

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "同事件时延·一手见证日期命中的行" not in out
    assert "一手见证日期命中的行" not in out
