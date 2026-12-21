"""A hit past row 400,000 was reported as 「未发现」 - a coverage claim produced by a query cap.

`search()` read the corpus with `ORDER BY <observed> LIMIT 400000` into `.fetchall()`, twice: once over
`observation` (ordered by `first_observed_at`) and once over `intel_event` (ordered by `first_detected_at`).
An **ascending** LIMIT keeps the oldest rows, so once the ledger held more than 400,000 rows the newest were
never scanned - and a title that was never scanned is printed as 「未发现」, which the report's own closing line
calls 「覆盖面的陈述」. That is the one number this baseline exists to produce, so a silent cap on it is a
measurement bug, not a performance detail.

Measured on a synthetic ledger 2026-12-20: 400,000 filler observations from 2020 plus one Masimo Rad-97 recall
(`event_at` 2024-02-20, `first_observed_at` 2024-02-25, sample date 2024-05-01) printed `found 0 / missed 1 /
discovery_rate 0.0`; with the cap removed it prints `found 1 / same_event 1 / discovery_rate 1.0 / 5.0 天`.

Both scans lost the cap and now iterate the cursor instead of materialising `.fetchall()`, so removing it does
not load the ledger into memory. These tests use 400,000 filler rows - the smallest number that crosses the old
boundary - in each table separately.
"""
from __future__ import annotations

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

# One fewer than the old LIMIT, plus the target below = 400,001 rows: the target sorts after the cut.
_FILLER_ROWS = 400_000

_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回/安全通告"}


def _baseline(tmp_path: Path) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": [_MASIMO]}, ensure_ascii=False), encoding="utf-8")
    return path


def _empty_db(tmp_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.executescript(_SCHEMA)
    return connection


def test_an_observation_after_row_400000_is_found_not_reported_missed(tmp_path: Path):
    connection = _empty_db(tmp_path)
    connection.executemany(
        "INSERT INTO observation VALUES (?,?,?,?,?,?)",
        ((f"filler-{i}", "src", "filler device observation", "2020-01-01T00:00:00Z", None, None)
         for i in range(_FILLER_ROWS)))
    connection.execute(
        "INSERT INTO observation VALUES (?,?,?,?,?,?)",
        ("obs-target", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z"))
    connection.commit()
    connection.close()

    report = run(str(tmp_path / "radar.db"), str(_baseline(tmp_path)))
    item = report["results"][0]

    assert report["found"] == 1, "the row is in the ledger; a cap must not turn it into a miss"
    assert report["missed"] == 0
    assert item["found"] is True
    assert item["same_event"] is True
    assert report["discovery_rate"] == 1.0
    assert item["latency_days"] == 5.0
    assert item["observations"] == 1, "the filler titles do not match; exactly the recall does"


def test_an_intel_event_after_row_400000_is_found_not_reported_missed(tmp_path: Path):
    connection = _empty_db(tmp_path)
    connection.executemany(
        "INSERT INTO intel_event VALUES (?,?,?,?,?)",
        ((f"evt-filler-{i}", "pma_supplement", "filler intel event",
          "2020-01-01T00:00:00Z", None) for i in range(_FILLER_ROWS)))
    connection.execute(
        "INSERT INTO intel_event VALUES (?,?,?,?,?)",
        ("evt-target", "pma_supplement", "Masimo Rad-97 PMA supplement",
         "2024-04-22T00:00:00Z", "2024-04-20T00:00:00Z"))
    connection.commit()
    connection.close()

    report = run(str(tmp_path / "radar.db"), str(_baseline(tmp_path)))
    item = report["results"][0]

    assert report["found"] == 1, "the intel_event scan had the same cap and the same silent miss"
    assert report["missed"] == 0
    assert item["found"] is True
    assert item["same_event"] is True
    assert item["latency_days"] == 2.0
    assert item["events"] == 1


def test_the_report_prints_the_deep_row_as_a_hit_not_a_miss(tmp_path: Path, capsys):
    connection = _empty_db(tmp_path)
    connection.executemany(
        "INSERT INTO observation VALUES (?,?,?,?,?,?)",
        ((f"filler-{i}", "src", "filler device observation", "2020-01-01T00:00:00Z", None, None)
         for i in range(_FILLER_ROWS)))
    connection.execute(
        "INSERT INTO observation VALUES (?,?,?,?,?,?)",
        ("obs-target", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z"))
    connection.commit()
    connection.close()

    assert main(["--db", str(tmp_path / "radar.db"), "--baseline", str(_baseline(tmp_path))]) == 0
    out = capsys.readouterr().out

    assert "同事件发现 1/1 (100.0%)" in out
    assert "未发现 0" in out
    assert "✗ masimo-rad97-2024" not in out, "a row the query never reached is not evidence of a miss"
