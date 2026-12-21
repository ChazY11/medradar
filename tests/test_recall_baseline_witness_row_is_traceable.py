"""The witness-date numerator must name the corpus row it counted, and that row must be the right one.

`discovery_rate_witness_dates` re-asks 「一手来源那天打印的记录我们看到了没有」 against `witness.date`. Until this
round the result carried only a boolean (`witness_same_event`) while the printed listing always showed `best` -
the row nearest the **sample's** hand-typed date. Measured on a synthetic ledger 2026-12-21 (HawkOne sample date
2024-09-01, witness date 2022-01-19; corpus holds a 2022-01-20 recall observed 2022-01-22 and a 2025-06-03 recall):
the headline row read 「世界日期 2025-06-03 ... 另一件事」 while the line above it said
「同事件发现·只算一手来源见证记录的日期 1/8」 - the numerator had no row behind it the reader could see, and the
row it did show belonged to another event.

Three behaviours are load-bearing:

1. `witness_best` is the row the witness-date judgment matched, picked by the same **earliest observation** rule
   as every other same-event pick (disclosure → discovery is the first time the corpus met the event).
2. `other_event_witness_same` counts rows the hand-typed date calls another event and the witness date calls the
   same one, and the CLI names them on the 「其中：」 line so 「另一件事」 cannot read as "no record was found".
3. The row's latency is printed under the same rules as the main row (`_latency_text`): a number with its basis,
   or which clock is missing - never a number computed from another row's date.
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

_HAWKONE_TITLE = "Medtronic HawkOne recall"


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


def _sample(tmp_path: Path) -> Path:
    path = tmp_path / "sample.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": [_HAWKONE]}, ensure_ascii=False), encoding="utf-8")
    return path


def _sidecar(sample: Path, verdict: str, witness_date: str | None, drift: int | None) -> Path:
    witness = {"date": witness_date, "record_id": "R-1", "text": "a device"} if witness_date else None
    path = sample.with_name(sample.stem + "_VERIFICATION.json")
    path.write_text(json.dumps({"schema": "medradar.recall_baseline_verification.v0",
                                "checked_at": "2026-12-21T00:00:00Z",
                                "sample": {"sha256": hashlib.sha256(sample.read_bytes()).hexdigest()},
                                "events": [{"id": "medtronic-hawkone-2024", "verdict": verdict,
                                            "drift_days": drift, "sample_date": "2024-09-01",
                                            "witness": witness}]}, ensure_ascii=False), encoding="utf-8")
    return path


# The witness-date hit (2022-01-19 ± 90 天) observed two days after publication: 2.0 天.
_WITNESS_HIT = ("w-2022", "openfda_recall", _HAWKONE_TITLE,
                "2022-01-22T00:00:00Z", "2022-01-20T00:00:00Z", "2022-01-20T00:00:00Z")
# Nearer the **sample's** hand-typed 2024-09-01, so it is the row the headline listing shows as 另一件事.
_OTHER_EVENT = ("w-2025", "openfda_recall", _HAWKONE_TITLE,
                "2025-06-04T00:00:00Z", "2025-06-03T00:00:00Z", "2025-06-03T00:00:00Z")


def test_the_witness_numerator_names_the_row_it_counted_and_the_cli_prints_it(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [_WITNESS_HIT, _OTHER_EVENT])
    sample = _sample(tmp_path)
    _sidecar(sample, "drifted", "2022-01-19", -956)

    report = run(str(db), str(sample))
    row = report["results"][0]

    assert report["discovery_rate"] == 0.0
    assert report["same_event"] == 0
    assert report["witness_dates_rated"] == 1
    assert report["witness_dates_same_event"] == 1
    # 「另一件事」 on the hand-typed date, the same event on the primary-source date - counted, not hidden.
    assert report["other_event_witness_same"] == 1
    assert row["same_event"] is False and row["witness_same_event"] is True
    witness_best = row["witness_best"]
    assert witness_best["id"] == "w-2022"
    assert witness_best["world_date"] == "2022-01-20"
    assert witness_best["latency_days"] == 2.0
    assert witness_best["latency_basis"] == "published_at→first_observed_at"

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "其中 1 条按一手见证记录的日期是同一件事" in out
    # The headline row is still the sample-date nearest one (another event) ...
    headline = next(line for line in out.splitlines() if line.strip().startswith("✓ "))
    assert "世界日期 2025-06-03" in headline and "另一件事" in headline
    # ... and the witness row is printed under it with its own date and clock.
    arrow = next(line for line in out.splitlines() if line.strip().startswith("↑ 一手见证日期"))
    assert "2022-01-19" in arrow
    assert "世界日期 2022-01-20" in arrow
    assert "时延      2.0 天（published_at→first_observed_at）" in arrow


def test_the_witness_row_takes_the_earliest_observation_among_same_event_duplicates(tmp_path: Path):
    """A later duplicate of the same recall cannot supply the witness-row latency: first time met wins."""
    duplicate = ("w-2022-dup", "openfda_other", _HAWKONE_TITLE,
                 "2026-01-01T00:00:00Z", "2022-01-21T00:00:00Z", "2022-01-21T00:00:00Z")
    db = _ledger(tmp_path, [_WITNESS_HIT, duplicate, _OTHER_EVENT])
    sample = _sample(tmp_path)
    _sidecar(sample, "drifted", "2022-01-19", -956)

    report = run(str(db), str(sample))
    witness_best = report["results"][0]["witness_best"]

    assert witness_best["id"] == "w-2022"
    assert witness_best["latency_days"] == 2.0


def test_no_witness_row_when_no_candidate_falls_on_the_witness_date(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [_OTHER_EVENT])
    sample = _sample(tmp_path)
    _sidecar(sample, "drifted", "2022-01-19", -956)

    report = run(str(db), str(sample))
    row = report["results"][0]

    assert row["witness_same_event"] is False
    assert row["witness_best"] is None
    assert report["witness_dates_same_event"] == 0
    assert report["other_event_witness_same"] == 0

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    assert "↑ 一手见证日期" not in out
    assert "按一手见证记录的日期是同一件事" not in out


def test_a_row_with_no_witness_date_carries_no_witness_row(tmp_path: Path):
    """No verification artifact: there is no witness date to judge against, so no row can be the witness hit."""
    db = _ledger(tmp_path, [_WITNESS_HIT, _OTHER_EVENT])
    sample = _sample(tmp_path)

    report = run(str(db), str(sample))
    row = report["results"][0]

    assert row["witness_date"] is None
    assert row["witness_same_event"] is None
    assert row["witness_best"] is None
    assert report["witness_dates_rated"] == 0
    assert report["other_event_witness_same"] == 0


def test_the_witness_row_cannot_print_a_latency_against_another_rows_date(tmp_path: Path, capsys):
    """The witness row's own observation precedes its own publication date: no number, and the clash is named."""
    contradicting = ("w-clash", "openfda_recall", _HAWKONE_TITLE,
                     "2022-01-10T00:00:00Z", "2022-01-20T00:00:00Z", "2022-01-20T00:00:00Z")
    db = _ledger(tmp_path, [contradicting, _OTHER_EVENT])
    sample = _sample(tmp_path)
    _sidecar(sample, "drifted", "2022-01-19", -956)

    report = run(str(db), str(sample))
    witness_best = report["results"][0]["witness_best"]

    assert witness_best["id"] == "w-clash"
    assert witness_best["latency_days"] is None
    assert witness_best["latency_missing"] == "observed_before_disclosed"

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    arrow = next(line for line in out.splitlines() if line.strip().startswith("↑ 一手见证日期"))
    assert "时延 未核（观测 2022-01-10 早于公开日期 2022-01-20）" in arrow
