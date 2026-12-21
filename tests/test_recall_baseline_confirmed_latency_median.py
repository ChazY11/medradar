"""The confirmed-date numerator carries its own latency median, on its own rows.

`latency_median_days` is computed over every row the **sample's hand-typed date** called the same event - a set
that includes the three drifted rows whose dates a primary record does not carry. So it cannot answer 「一手来源
确认过日期的那些命中，我们是多久看到的」. The confirmed rate (`confirmed_dates_same_event`) already has its own
denominator; its numerator now has its own latency median too, printed right under it.

Three behaviours are load-bearing:

1. The median is over `confirmed_dates_same_event` only: a same-event hit whose date drifted can hold the
   headline median up (or down) and still be absent from the confirmed one. The two medians answer different
   questions and are printed separately with their own counts.
2. A confirmed row whose observation precedes its own publication date has no number (`_latency_of` names the
   clash), leaves the median, and is counted in `confirmed_latency_inconsistent` - a drifted row with the same
   clash is **not** counted there, because it is not in the confirmed row set.
3. No verification artifact (or a stale one) means no confirmed denominator, so no confirmed latency at all and
   no CLI line.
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

_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回"}
_GETINGE = {"id": "getinge-hamilton-2024", "date": "2024-02-01", "kind": "safety_event",
            "company_any": ["Getinge"], "product_any": ["HAMILTON"],
            "what": "Getinge HAMILTON 呼吸机召回"}

# Masimo: confirmed date, published 2024-04-20, observed 2024-04-25 -> 5.0 天.
_MASIMO_HIT = ("m-1", "openfda_recall", "Masimo Rad-97 recall",
               "2024-04-25T00:00:00Z", "2024-04-20T00:00:00Z", "2024-04-20T00:00:00Z")
# Getinge: drifted date (drift +104), still a headline same-event hit: published 2024-02-10,
# observed 2024-03-01 -> 20.0 天.
_GETINGE_HIT = ("g-1", "openfda_recall", "Getinge HAMILTON recall",
                "2024-03-01T00:00:00Z", "2024-02-10T00:00:00Z", "2024-02-10T00:00:00Z")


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


def _sidecar(sample: Path, events: list[dict], *, sha: str | None = None) -> Path:
    path = sample.with_name(sample.stem + "_VERIFICATION.json")
    recorded = sha or hashlib.sha256(sample.read_bytes()).hexdigest()
    path.write_text(json.dumps({"schema": "medradar.recall_baseline_verification.v0",
                                "checked_at": "2026-12-21T00:00:00Z",
                                "sample": {"sha256": recorded},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def _verdict(event_id: str, verdict: str, drift: int | None = None) -> dict:
    return {"id": event_id, "verdict": verdict, "drift_days": drift, "sample_date": "2024-05-01"}


def test_the_confirmed_median_leaves_the_drifted_hit_out(tmp_path: Path, capsys):
    """Headline median over both same-event hits (5.0, 20.0 -> 12.5); confirmed median is 5.0 alone."""
    db = _ledger(tmp_path, [_MASIMO_HIT, _GETINGE_HIT])
    sample = _sample(tmp_path, [_MASIMO, _GETINGE])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "confirmed", -19),
                      _verdict("getinge-hamilton-2024", "drifted", 104)])

    report = run(str(db), str(sample))

    assert report["same_event"] == 2
    assert report["latency_n"] == 2
    assert report["latency_median_days"] == 12.5, "headline denominator keeps the drifted row"
    assert report["confirmed_dates_same_event"] == 1
    assert report["confirmed_latency_n"] == 1
    assert report["confirmed_latency_median_days"] == 5.0
    assert report["confirmed_latency_inconsistent"] == 0

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "同事件时延·一手来源 confirmed 的日期命中的行 5.0 天（1 条可计）" in out
    # The line sits with the fraction whose numerator it summarises.
    assert out.index("同事件发现·只算一手来源 confirmed 的日期") < out.index(
        "同事件时延·一手来源 confirmed 的日期命中的行")
    assert "时延 未核" not in out


def test_a_confirmed_row_with_contradicting_clocks_enters_no_median(tmp_path: Path, capsys):
    """The clash is counted on the confirmed row set only: the drifted row's clash belongs to the headline set."""
    db = _ledger(tmp_path, [
        ("m-clash", "openfda_recall", "Masimo Rad-97 recall",
         "2024-04-10T00:00:00Z", "2024-04-20T00:00:00Z", "2024-04-20T00:00:00Z"),
        ("g-clash", "openfda_recall", "Getinge HAMILTON recall",
         "2024-02-01T00:00:00Z", "2024-02-10T00:00:00Z", "2024-02-10T00:00:00Z"),
    ])
    sample = _sample(tmp_path, [_MASIMO, _GETINGE])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "confirmed", -19),
                      _verdict("getinge-hamilton-2024", "drifted", 104)])

    report = run(str(db), str(sample))

    assert report["same_event"] == 2
    assert report["confirmed_dates_same_event"] == 1
    assert report["confirmed_latency_n"] == 0
    assert report["confirmed_latency_median_days"] is None
    assert report["confirmed_latency_inconsistent"] == 1, "only the confirmed row's clash is counted"
    assert report["latency_inconsistent"] == 2, "the headline set holds both clashes"

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "同事件时延·一手来源 confirmed 的日期命中的行 —（0 条可计）" in out
    assert "时延 未核 1 条（一手来源 confirmed 的日期命中的行）" in out
    assert "同事件时延·一手来源 confirmed 的日期命中的行 -" not in out


def test_a_stale_artifact_means_no_confirmed_latency_and_no_line(tmp_path: Path, capsys):
    sample = _sample(tmp_path, [_MASIMO])
    _sidecar(sample, [_verdict("masimo-rad97-2024", "confirmed", -19)], sha="0" * 64)

    report = run(str(_ledger(tmp_path, [_MASIMO_HIT])), str(sample))

    assert report["confirmed_dates_rated"] == 0
    assert report["confirmed_latency_n"] == 0
    assert report["confirmed_latency_median_days"] is None
    assert report["confirmed_latency_inconsistent"] == 0

    assert main(["--db", str(_ledger(tmp_path, [_MASIMO_HIT])), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "日期核验（一手来源）已过期" in out
    assert "一手来源 confirmed 的日期命中的行" not in out
