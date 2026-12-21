"""The baseline's latency column subtracted the sample's hand-entered date, not the row's own public date.

Measured on a synthetic ledger 2026-12-11 (the production ledger is not on this box; the shape is what R20
printed): a recall disclosed **2024-02-20** and first observed **2024-02-25** - a five-day discovery - printed
**−66.0 天**, because latency was `first_observed_at − baseline date` and the baseline date was 2024-05-01.
A row carrying no date at all still printed a confident number while the same line read 「世界日期未核」.

Latency is now **disclosure → discovery**:

* observations: `published_at`, falling back to `event_at`, to `first_observed_at`;
* intel events: `event_date` to `first_detected_at`;
* no usable public date means **no number** (`latency_days: null`), and the line says so;
* the report's median covers only same-event rows that carry a number, and says how many that is.

`search` also lost the window arguments it never applied, and the report no longer prints a window: the match is
corpus-wide by design, and saying `-90d..+540d` while applying nothing was a false statement about the query.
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
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


# Sample date 2024-05-01 is deliberately **after** the disclosure: that is what produced the −66.0 天.
_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回/安全通告"}


def test_latency_is_the_rows_own_disclosure_to_our_observation(tmp_path: Path):
    """Disclosed 2024-02-20, first observed 2024-02-25 → **5.0 days**, not −66.0 against the sample date."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["same_event"] is True
    assert item["latency_days"] == 5.0, "five days after disclosure is five days, whatever the sample date says"
    assert item["latency_basis"] == "published_at→first_observed_at"


def test_published_at_is_preferred_over_event_at(tmp_path: Path):
    """A recall initiated 2024-02-15 and posted 2024-02-20 is **disclosed** on 2024-02-20, seen 2024-02-25."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "2024-02-15T00:00:00Z", "2024-02-20T00:00:00Z")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["same_event"] is True, "event_at 2024-02-15 is 76 days from the sample date, inside ±90"
    assert item["latency_days"] == 5.0, "measured from published_at 2024-02-20, not event_at 2024-02-15"
    assert item["latency_basis"] == "published_at→first_observed_at"


def test_event_at_is_the_fallback_when_there_is_no_published_at(tmp_path: Path):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "2024-02-18T00:00:00Z", None)])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["latency_days"] == 7.0
    assert item["latency_basis"] == "event_at→first_observed_at"


def test_an_intel_event_measures_event_date_to_first_detected_at(tmp_path: Path):
    db = _ledger(tmp_path, [], [("evt-1", "pma_supplement", "Masimo Rad-97 PMA supplement",
                                 "2024-04-22T00:00:00Z", "2024-04-20T00:00:00Z")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["same_event"] is True
    assert item["latency_days"] == 2.0
    assert item["latency_basis"] == "event_date→first_detected_at"



def test_either_of_a_recalls_two_dates_puts_it_in_the_same_event_window(tmp_path: Path, capsys):
    """Initiated 2023-11-01, posted 2024-05-01, first observed 2024-05-03, sample date 2024-05-01.

    `docs/DATA_STRATEGY.md` §2d measured the two dates 67 days apart on the live endpoint and wrote
    「两者可以差几个月」. Judging 「同一件事」 on `event_at` alone printed `same_event False` / `另一件事` on the
    same line as `时延 2.0 天（published_at→first_observed_at）`: the verdict and the clock disagreed about which
    date defines the event, and a recall we had discovered was counted as a miss.
    """
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-05-03T00:00:00Z", "2023-11-01T00:00:00Z", "2024-05-01T00:00:00Z")])
    baseline = _baseline(tmp_path, [_MASIMO])
    report = run(str(db), str(baseline))
    item = report["results"][0]

    assert item["same_event"] is True, "published_at 2024-05-01 is the sample date itself"
    assert item["latency_days"] == 2.0
    assert item["world_date"] == "2024-05-01", "the nearest of the row's own dates is the one printed"
    assert item["world_basis"] == "published_at"
    assert report["discovery_rate"] == 1.0

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out
    assert "世界日期 2024-05-01（published_at）" in out
    assert "同一件事" in out
    assert "另一件事" not in out


def test_two_dates_both_outside_the_window_still_make_it_another_event(tmp_path: Path):
    """「任一日期在窗口内」 must not turn every same-company row into this event."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2026-10-19T00:00:00Z", "2026-10-10T00:00:00Z", "2026-10-19T00:00:00Z")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["same_event"] is False
    assert report["same_event"] == 0

def test_no_public_date_means_no_latency_number(tmp_path: Path, capsys):
    """The row used to print a confident latency while its own line read 「世界日期未核」."""
    db = _ledger(tmp_path, [("obs-undated", "openfda_recall", "Masimo Rad-97 recall",
                             "2026-01-01T00:00:00Z", None, None)])
    baseline = _baseline(tmp_path, [_MASIMO])
    report = run(str(db), str(baseline))
    item = report["results"][0]

    assert item["found"] is True
    assert item["latency_days"] is None, "no public date, no number"
    assert item["latency_basis"] is None
    assert item["latency_missing"] == "disclosed"
    assert report["latency_n"] == 0
    assert report["latency_median_days"] is None

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out
    assert "时延 未核（无公开日期）" in out
    assert "世界日期未核" in out


def test_a_malformed_published_at_falls_back_to_event_at(tmp_path: Path):
    """One bad string must not blank the latency when the row has another usable date."""
    db = _ledger(tmp_path, [("obs-bad-pub", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "not-a-date")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["latency_days"] == 5.0
    assert item["latency_basis"] == "event_at→first_observed_at"


def test_the_median_covers_only_same_event_rows_that_carry_a_number(tmp_path: Path):
    """A same-event row with no clock, and a row for a *different* event, do not enter the median."""
    philips = {"id": "philips-trilogy-2024", "date": "2024-05-01", "kind": "safety_event",
               "company_any": ["Philips"], "product_any": ["Trilogy"], "what": "Philips Trilogy 召回"}
    abbott = {"id": "abbott-heartmate-2024", "date": "2024-05-01", "kind": "safety_event",
              "company_any": ["Abbott"], "product_any": ["HeartMate"], "what": "Abbott HeartMate 召回"}
    db = _ledger(tmp_path, [
        # Masimo: disclosed 2024-02-20, seen 2024-02-24 → 4.0 days, same event (71 days from the sample date)
        ("obs-this", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-24T00:00:00Z", "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z"),
        # Philips: dated 2024-03-01 (61 days from the sample date → same event) but no `first_observed_at`,
        # so there is no clock to subtract: counted in `same_event`, excluded from the median.
        ("obs-no-clock", "openfda_recall", "Philips Trilogy recall",
         None, "2024-03-01T00:00:00Z", "2024-03-01T00:00:00Z"),
        # Abbott: same company and product, but 2026 - another event, and its 0.0-day latency is not a
        # discovery of the 2024 event either.
        ("obs-other", "openfda_recall", "Abbott HeartMate recall",
         "2026-10-19T00:00:00Z", "2026-10-19T00:00:00Z", "2026-10-19T00:00:00Z"),
    ])
    baseline = _baseline(tmp_path, [_MASIMO, philips, abbott])
    report = run(str(db), str(baseline))

    assert report["same_event"] == 2, "Masimo and Philips are dated inside ±90 days; Abbott is not"
    assert report["latency_n"] == 1
    assert report["latency_median_days"] == 4.0
    philips_item = next(item for item in report["results"] if item["id"] == "philips-trilogy-2024")
    assert philips_item["latency_days"] is None
    assert philips_item["latency_missing"] == "observed", "it has a disclosure date; the clock is what is missing"
    assert report["match_scope"] == "corpus-wide"
    assert report["same_event_days"] == 90


def test_the_report_no_longer_prints_a_window_it_never_applied(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z")])
    baseline = _baseline(tmp_path, [_MASIMO])
    report = run(str(db), str(baseline))

    assert "window" not in report, "the query is corpus-wide; a window in the report is a false statement"
    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out
    assert "全库匹配" in out
    assert "窗口 -" not in out
    assert "同事件时延中位数 5.0 天（1 条可计）" in out
    assert "published_at→first_observed_at" in out


def test_search_takes_the_event_alone(tmp_path: Path):
    """The window parameters were never applied; keeping them invited the belief that they were."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z")])
    connection = sqlite3.connect(db)
    connection.row_factory = sqlite3.Row
    try:
        item = search(connection, _MASIMO)
    finally:
        connection.close()

    assert item["found"] is True
    assert item["same_event"] is True
