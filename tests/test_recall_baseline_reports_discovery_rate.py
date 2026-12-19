"""The missed-detection baseline printed the question nobody asked.

Measured 2026-12-11 (EVOLUTION-002 R20, `docs/radar/RECALL_BASELINE_V0_RESULT.md`): keyword coverage **8/10**,
same event within ±90 days **1/10**. The instrument itself printed `命中 8 · 未发现 2` — the one number the
write-up had to correct by hand, on the screen, every time it ran. The founder's objective function is the other
one: discovery rate on real events.

So the report now carries both, separately, with `discovery_rate` on the first line and `keyword_coverage` labelled
as coverage. Two further defects in the same code path are pinned here because they changed the verdict:

* an undated candidate borrowed the baseline's own date, scored distance **0**, and outranked every dated row -
  the event read "world date not verified" while a dated match for the same event sat in the same list;
* a malformed `event_at` raised inside `run()` and aborted the whole baseline.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import main, run, search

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
                                "match_rule": {"window_before_days": 90, "window_after_days": 540},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回/安全通告"}


def test_a_later_event_on_the_same_product_is_coverage_not_discovery(tmp_path: Path):
    """The exact shape R20 found on production: same company, same product, **another** event 963 days later."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 pulse oximeter recall",
                             "2026-10-19T00:00:00Z", "2026-10-19T00:00:00Z", None)])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))

    assert report["found"] == 1, "the title words are there, so the corpus does cover the company and product"
    assert report["keyword_coverage"] == 1.0
    assert report["same_event"] == 0, "a 963-day gap is another event, not this one"
    assert report["discovery_rate"] == 0.0
    assert report["results"][0]["same_event"] is False


def test_a_dated_hit_inside_the_window_is_the_event(tmp_path: Path):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-20T00:00:00Z", "2024-02-15T00:00:00Z", None)])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))

    assert report["same_event"] == 1
    assert report["discovery_rate"] == 1.0
    assert report["results"][0]["same_event"] is True


def test_an_undated_row_does_not_outrank_a_dated_one(tmp_path: Path):
    """The undated row used to win on distance 0, hiding the dated match that actually answered the question."""
    db = _ledger(tmp_path, [
        ("obs-undated", "openfda_recall", "Masimo Rad-97 recall, no dates", "2026-01-01T00:00:00Z", None, None),
        ("obs-dated", "openfda_recall", "Masimo Rad-97 recall", "2024-02-20T00:00:00Z", "2024-02-15T00:00:00Z", None),
    ])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["same_event"] is True, "the dated match is the answer; the undated row is not evidence either way"
    assert item["best"]["id"] == "obs-dated"


def test_a_malformed_world_date_does_not_abort_the_baseline(tmp_path: Path):
    """`_moment(best["world_date"])` used to be called unguarded, so one bad string ended the whole run."""
    db = _ledger(tmp_path, [
        ("obs-bad", "openfda_recall", "Masimo Rad-97 recall", "2026-01-01T00:00:00Z", "not-a-date", None),
        ("obs-dated", "openfda_recall", "Masimo Rad-97 recall", "2024-02-20T00:00:00Z", "2024-02-15T00:00:00Z", None),
    ])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))

    assert report["results"][0]["same_event"] is True
    assert report["results"][0]["best"]["id"] == "obs-dated"


def test_a_malformed_world_date_is_unverified_not_another_event(tmp_path: Path, capsys):
    """The label keyed off `best["world_date"]` truthiness, so a malformed string read as 「另一件事」 and was
    printed verbatim where a date belongs. A date we cannot parse is 「世界日期未核」, same as a missing one."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2026-01-01T00:00:00Z", "not-a-date", None)])
    baseline = _baseline(tmp_path, [_MASIMO])
    report = run(str(db), str(baseline))
    item = report["results"][0]

    assert item["same_event"] is False
    assert item["world_date"] is None, "a malformed date is not a date"

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out
    assert "世界日期未核" in out
    assert "另一件事" not in out
    assert "not-a-date" not in out


def test_an_event_with_no_dated_match_is_reported_unrated_not_same(tmp_path: Path):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2026-01-01T00:00:00Z", None, None)])
    connection = sqlite3.connect(db)
    connection.row_factory = sqlite3.Row  # what `_ro` sets; `search` reads rows by column name
    # `search` no longer takes the window it never applied (see
    # tests/test_recall_baseline_latency_is_disclosure_to_discovery.py); the assertions are unchanged.
    item = search(connection, _MASIMO)
    connection.close()

    assert item["found"] is True
    assert item["same_event"] is False, "no world date means we cannot claim this is the same event"
    assert item["date_agrees_with_world"] is False


def test_the_headline_is_the_discovery_rate_and_coverage_says_it_is_not_one(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 pulse oximeter recall",
                             "2026-10-19T00:00:00Z", "2026-10-19T00:00:00Z", None)])
    baseline = _baseline(tmp_path, [_MASIMO])

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out

    assert "同事件发现 0/1 (0.0%)" in out
    assert "关键词覆盖 1/1 (100.0%)" in out
    assert out.index("同事件发现") < out.index("关键词覆盖"), "the founder's metric is printed first"
    assert "**不是**发现了同一件事" in out
    assert "另一件事" in out, "a dated hit 963 days away is named as a different event, not left as a tick"
