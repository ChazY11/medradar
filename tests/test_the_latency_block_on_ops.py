"""R31: the objective function on the page, with the three mistakes it could make.

`docs/DATA_STRATEGY.md` says what this product is judged on: how fast we find a material change that was publicly
disclosed. R29 made that number reproducible, R30 made its clock correct - and it still lived in a CLI tool, so
`/ops` could show twenty numbers and not the one that matters.

The tests below pin the ways this block could lie:

1. **averaging live with backfill** - one median over everything says "1,637 hours" and hides that the radar is
   sub-hour; the two are printed separately and never summed.
2. **letting a negative latency into the median** - a timezone bug becomes a score. Negatives are counted and
   named separately (R30 fixed the writers; the rows already written keep their stamps).
3. **printing 0 when the metric cannot be computed** - an unreadable ledger prints a dash and says so, because a
   confident zero is worse than a blank.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.radar.latency import block, summary


def _ledger(path: Path, rows: list[tuple]) -> str:
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE intel_event (source_id TEXT, source_published_at TEXT, event_date TEXT,"
        " first_detected_at TEXT, discovery_phase TEXT)")
    connection.executemany(
        "INSERT INTO intel_event VALUES (?,?,?,?,?)", rows)
    connection.commit()
    connection.close()
    return str(path)


def test_live_and_backfill_are_never_averaged(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db", [
        # live: 1 h and 3 h after disclosure
        ("news_prnews_health", "2026-12-10T08:00:00+00:00", "2026-12-10", "2026-12-10T09:00:00+00:00", "live"),
        ("news_prnews_health", "2026-12-10T08:00:00+00:00", "2026-12-10", "2026-12-10T11:00:00+00:00", "live"),
        # backfill: 30 days and 60 days
        ("uspto_patents", "2026-01-01T00:00:00+00:00", "2026-01-01", "2026-03-01T00:00:00+00:00", "backfill"),
        ("uspto_patents", "2026-01-01T00:00:00+00:00", "2026-01-01", "2026-04-01T00:00:00+00:00", "backfill"),
    ])
    data = summary(db)
    assert data["live"] == 2 and data["live_median_hours"] == 2.0
    assert data["backfill"] == 2 and data["backfill_median_hours"] > 1000
    # If these were ever averaged, the median of all four would be far above 2 and the radar would look slow.
    assert data["live_median_hours"] < 10 < data["backfill_median_hours"]


def test_a_negative_latency_is_counted_not_scored(tmp_path: Path):
    # The first row is ~20 h negative, which the declared UTC+8 offset (+8) cannot explain, so it stays a clock
    # disagreement. (A negative the declared offset *does* explain is corrected on read and reported - see
    # test_the_ops_latency_agrees_with_the_instrument.py, which now covers that case.)
    db = _ledger(tmp_path / "radar.db", [
        ("hkex_news", "2026-12-09T09:14:00+00:00", "2026-12-09", "2026-12-08T13:19:33+00:00", "live"),
        ("hkex_news", "2026-12-08T08:00:00+00:00", "2026-12-08", "2026-12-08T10:00:00+00:00", "live"),
    ])
    data = summary(db)
    assert data["clock_disagreements"] == 1
    assert data["live"] == 1, "the negative row must not enter the live population"
    assert data["live_median_hours"] == 2.0
    assert data["corrected_rows"] == 0, "an offset that leaves the value negative must not be applied"


def test_the_disclosure_clock_is_used_not_the_event_date(tmp_path: Path):
    """A procurement award published today whose contract started in 2022 is fast, not four years slow."""
    db = _ledger(tmp_path / "radar.db", [
        ("usaspending_procurement", "2026-12-10T08:00:00+00:00", "2022-12-01",
         "2026-12-10T10:00:00+00:00", "live"),
    ])
    assert summary(db)["live_median_hours"] == 2.0


def test_an_unreadable_ledger_prints_a_dash_not_a_zero(tmp_path: Path):
    missing = str(tmp_path / "nope.db")
    assert summary(missing)["available"] is False
    rendered = block(missing)
    assert "台账读不到" in rendered
    assert "0.00 小时" not in rendered


def test_the_block_names_the_fastest_sources(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db", [
        ("news_prnews_health", "2026-12-10T08:00:00+00:00", "2026-12-10", "2026-12-10T08:30:00+00:00", "live"),
        ("openfda_recall", "2026-11-01T08:00:00+00:00", "2026-11-01", "2026-12-01T08:00:00+00:00", "backfill"),
    ])
    rendered = block(db)
    assert "news_prnews_health 0.50h" in rendered
    assert "补课" in rendered and "实时发现" in rendered
