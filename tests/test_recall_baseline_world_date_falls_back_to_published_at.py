"""A malformed `event_at` kept the row undated even when `published_at` carried a usable date.

The declared rule (`docs/radar/RECALL_BASELINE_V0.json` → `match_rule.world_date`) says
「observation 取 event_at，**缺失或格式不对时**退回 published_at」. The code said
`hit.get("event_at") or hit.get("published_at")`, which falls back only when `event_at` is **empty**
— a non-empty string that is not a date (e.g. `not-a-date`) was kept as the world date,
`_parse_or_none` turned it into None, and the row read 「世界日期未核」 / 「另一件事」.

Worse, the same row's latency column **did** fall back (`published_at` → `event_at`), so the tool
called a date unusable in one column and used it in the next.

Measured on a synthetic ledger (2026-12-20; the production ledger is not on this box):
`event_at = "not-a-date"`, `published_at = "2024-02-20"`, `first_observed_at = "2024-02-25T00:00:00Z"`,
sample date `2024-05-01` printed

    world_date: null, same_event: false, discovery_rate 0.0, latency_days 5.0 (published_at→first_observed_at)

so the disclosure was reported as 「世界日期未核」 while a 5.0-day disclosure→discovery number sat in the
next column. After the fix: `world_date 2024-02-20`, `same_event true`, `discovery_rate 1.0`.

Precedence is unchanged: a **valid** `event_at` still outranks `published_at` for the world date (it is when
the thing happened in the world), while the latency still measures from `published_at` (when it became public).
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


def _ledger(tmp_path: Path, observations: list[tuple], events: list[tuple] | None = None) -> Path:
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations)
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", events or [])
    connection.commit()
    connection.close()
    return db


def _baseline(tmp_path: Path, events: list[dict]) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回/安全通告"}


def test_a_malformed_event_at_falls_back_to_published_at_for_the_world_date(tmp_path: Path):
    """event_at is not a date, published_at is 2024-02-20 (71 days from the sample date) → same event."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "not-a-date", "2024-02-20T00:00:00Z")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["world_date"] == "2024-02-20", "a malformed event_at falls through to published_at"
    assert item["same_event"] is True, "2024-02-20 is 71 days from the sample date, inside ±90"
    assert report["discovery_rate"] == 1.0
    # The two columns must now agree about which date the row carries.
    assert item["latency_days"] == 5.0
    assert item["latency_basis"] == "published_at→first_observed_at"


def test_the_report_line_no_longer_reads_world_date_unverified_for_that_row(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "not-a-date", "2024-02-20T00:00:00Z")])
    baseline = _baseline(tmp_path, [_MASIMO])

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out

    assert "世界日期 2024-02-20" in out
    assert "同一件事" in out
    assert "世界日期未核" not in out
    assert "同事件发现 1/1 (100.0%)" in out


def test_a_valid_event_at_still_outranks_published_at_for_the_world_date(tmp_path: Path):
    """The fallback must not flip the precedence: event_at is when it happened, published_at when it was posted."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "2024-02-15T00:00:00Z", "2024-02-20T00:00:00Z")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["world_date"] == "2024-02-15", "world date is the day it happened, not the day it was posted"
    assert item["latency_days"] == 5.0, "latency is still disclosure (published_at) → discovery"
    assert item["latency_basis"] == "published_at→first_observed_at"


def test_a_malformed_event_at_with_no_published_at_is_still_unverified(tmp_path: Path):
    """No usable date anywhere is 「世界日期未核」, exactly as before — the fix adds no invented date."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2026-01-01T00:00:00Z", "not-a-date", None)])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["found"] is True
    assert item["world_date"] is None
    assert item["same_event"] is False
    assert report["discovery_rate"] == 0.0
    assert report["keyword_coverage"] == 1.0


def test_a_date_only_published_at_is_a_usable_fallback(tmp_path: Path):
    """A regulator's posted date often carries no time; it parses as UTC like every other date-only value."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "not-a-date", "2024-02-20")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["world_date"] == "2024-02-20"
    assert item["same_event"] is True
    assert item["latency_days"] == 5.0


def test_an_intel_event_with_a_malformed_event_date_stays_unverified(tmp_path: Path):
    """No fallback was ever declared for intel events (`event_date` is the only date they carry)."""
    db = _ledger(tmp_path, [], [("evt-1", "pma_supplement", "Masimo Rad-97 PMA supplement",
                                 "2024-04-22T00:00:00Z", "not-a-date")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["found"] is True
    assert item["world_date"] is None
    assert item["same_event"] is False
    assert item["latency_days"] is None, "no public date means no disclosure→discovery number"


def test_the_declared_rule_names_the_fallback_the_tool_now_applies():
    """The declaration in the sample file said this all along; the tool is what was wrong. Pinned so it stays so."""
    from tools.ops.recall_baseline import _first_dated

    rule = json.loads((Path(__file__).resolve().parents[1] / "docs" / "radar"
                       / "RECALL_BASELINE_V0.json").read_text(encoding="utf-8"))["match_rule"]
    assert "格式不对" in rule["world_date"] and "published_at" in rule["world_date"]
    assert _first_dated("not-a-date", "2024-02-20") == "2024-02-20"
    assert _first_dated(None, "2024-02-20") == "2024-02-20"
    assert _first_dated("2024-02-15", "2024-02-20") == "2024-02-15"
    assert _first_dated("not-a-date", None) is None
