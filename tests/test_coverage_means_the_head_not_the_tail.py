"""R46: "verified recently" needs the head of each stream, not the tail of the table.

Measured 2026-12-11: 1,246 of 1,999 events (62.3%) had `last_verified_at` inside 48 hours. Read as coverage, that
looks like a third of the radar is idle. It is not: `sec_edgar`'s 192 events are simply older than its three-day scan
window, so they can never be re-verified. Counting the tail with a rolling window measures the window, not the
watching.

So the tool asks two different questions:

* **head freshness** - when was each source's newest event last confirmed? A stale head means that stream stopped
  being watched; a stale tail is the normal result of a window.
* **the never-verified count** - 442 events written in the previous three days had `last_verified_at IS NULL`, i.e.
  the freshest records were the ones with no stamp at all. That is backwards, and it was a writer bug (fixed the same
  round): an adapter leaving the field empty made the INSERT store NULL.

Both failure modes are silent - nothing errors, a coverage number just reads low in a way that looks like idleness.
The tests exist because of that silence.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.ops.verification_coverage import coverage

NOW = datetime.now(timezone.utc)


def _db(path: Path, rows: list[tuple[str, str, str | None]]) -> str:
    """rows: (source, newest_event_day, newest_verified_iso_or_None)"""
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, source_published_at TEXT,"
                       " event_date TEXT, first_detected_at TEXT, last_verified_at TEXT)")
    for index, (source, day, verified) in enumerate(rows):
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"e{index}", source, day, day, day, verified))
    connection.commit()
    connection.close()
    return str(path)


def _row(report: dict, source: str) -> dict:
    return next(item for item in report["rows"] if item["source"] == source)


def test_a_recently_verified_head_is_ok(tmp_path: Path):
    db = _db(tmp_path / "r.db", [("fresh", "2026-12-10", (NOW - timedelta(hours=1)).isoformat())])
    row = _row(coverage(db), "fresh")
    assert row["verdict"] == "OK"
    assert row["head_age_hours"] < 2


def test_a_head_older_than_the_window_is_stale(tmp_path: Path):
    db = _db(tmp_path / "r.db", [("quiet", "2026-12-03", (NOW - timedelta(days=3)).isoformat())])
    report = coverage(db)
    assert _row(report, "quiet")["verdict"] == "STALE-HEAD"
    assert report["stale_head"] == ["quiet"]


def test_a_source_with_no_verification_stamp_at_all_is_never_verified(tmp_path: Path):
    db = _db(tmp_path / "r.db", [("ghost", "2026-12-08", None)])
    report = coverage(db)
    assert _row(report, "ghost")["verdict"] == "NEVER-VERIFIED"
    assert report["never_verified_sources"] == ["ghost"]
    assert report["never_verified"] == 1


def test_the_share_counts_events_not_sources(tmp_path: Path):
    db = _db(tmp_path / "r.db", [
        ("a", "2026-12-10", (NOW - timedelta(hours=1)).isoformat()),
        ("a", "2026-12-09", (NOW - timedelta(days=5)).isoformat()),
        ("b", "2026-12-03", (NOW - timedelta(days=5)).isoformat()),
    ])
    report = coverage(db)
    assert report["events"] == 3
    assert report["verified_48h"] == 1
    assert report["share_48h"] == round(1 / 3, 4)


def test_one_late_row_does_not_make_a_source_stale(tmp_path: Path):
    """The head decides: an old row behind a fresh one is the window doing its job."""
    db = _db(tmp_path / "r.db", [
        ("a", "2026-12-10", (NOW - timedelta(hours=1)).isoformat()),
        ("a", "2026-11-01", (NOW - timedelta(days=40)).isoformat()),
    ])
    assert _row(coverage(db), "a")["verdict"] == "OK"


def test_the_staleness_threshold_follows_the_source_own_rhythm(tmp_path: Path):
    """health_canada publishes every ~85 days; a 59-hour head is normal for it, not stale.

    R47 used `declared 24h x 2.5 = 60h`, so its verdict flipped between OK and STALE-HEAD across rounds -
    the coefficient was speaking, not the data. The ruler is now the measured p90 gap.
    """
    connection = sqlite3.connect(tmp_path / "r.db")
    connection.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, source_published_at TEXT,"
                       " event_date TEXT, first_detected_at TEXT, last_verified_at TEXT)")
    # three publication days ~85 apart, newest 59h old
    for index, days_ago in enumerate((59 / 24, 85, 170)):
        day = (NOW - timedelta(days=days_ago)).isoformat()
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"e{index}", "slow", day, day, day, day))
    connection.execute("CREATE TABLE source_state (source_id TEXT, cadence_hours REAL)")
    connection.execute("INSERT INTO source_state VALUES ('slow', 24)")
    connection.commit()
    connection.close()
    report = coverage(str(tmp_path / "r.db"))
    row = next(item for item in report["rows"] if item["source"] == "slow")
    assert row["verdict"] == "OK", row
    assert row["stale_after_hours"] >= 80 * 24, "the ruler is the measured interval, not a coefficient"
    assert row["ruler"] in ("measured-p90", "measured-thin")


def test_a_source_with_few_samples_falls_back_and_says_so(tmp_path: Path):
    """Two publication days are not a rhythm; the declared cadence is used and labelled as a fallback."""
    connection = sqlite3.connect(tmp_path / "r.db")
    connection.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, source_published_at TEXT,"
                       " event_date TEXT, first_detected_at TEXT, last_verified_at TEXT)")
    for index, days_ago in enumerate((3, 4)):
        day = (NOW - timedelta(days=days_ago)).isoformat()
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"e{index}", "thin", day, day, day, day))
    connection.execute("CREATE TABLE source_state (source_id TEXT, cadence_hours REAL)")
    connection.execute("INSERT INTO source_state VALUES ('thin', 6)")
    connection.commit()
    connection.close()
    row = next(item for item in coverage(str(tmp_path / "r.db"))["rows"] if item["source"] == "thin")
    assert row["ruler"] == "declared-x2.5"
    assert row["stale_after_hours"] == 15.0
    assert row["interval_samples"] == 2


def test_a_fast_source_with_a_stale_head_is_still_caught(tmp_path: Path):
    """The measured ruler must not become a way to explain away a real stall."""
    db = _db(tmp_path / "fast.db", [("fast", "2026-12-10", (NOW - timedelta(days=6)).isoformat())])
    connection = sqlite3.connect(db)
    for index, days_ago in enumerate(range(1, 8)):
        day = (NOW - timedelta(days=days_ago)).isoformat()[:10]
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"x{index}", "fast", day, day, day, day))
    connection.commit()
    connection.close()
    row = next(item for item in coverage(db)["rows"] if item["source"] == "fast")
    assert row["verdict"] == "STALE-HEAD", row


def test_a_thin_source_uses_the_upstream_hit_rate_not_the_floor(tmp_path: Path):
    """news_mdo: 2 events, no measurable rhythm, but its feed yields ~3 days per matching item.

    A 12-hour floor judged a deal-lead lane by a news cadence. The middle ruler - feed hits - is weaker than a
    measured rhythm and much stronger than the floor, and it is labelled so a reader knows which.
    """
    db = _db(tmp_path / "thin.db", [("news_mdo", "2026-12-10", (NOW - timedelta(hours=20)).isoformat())])
    report = coverage(db, hit_rates={"news_mdo": {"items": 25, "matched": 2, "span_days": 6, "gap_days": 3.0}})
    row = next(item for item in report["rows"] if item["source"] == "news_mdo")
    assert row["ruler"] == "feed-hit-rate"
    assert row["stale_after_hours"] == 72.0
    assert row["verdict"] == "OK", "20 h inside a 3-day production interval is not stale"
    assert row["hit_rate"]["matched"] == 2


def test_without_upstream_evidence_the_floor_still_applies(tmp_path: Path):
    db = _db(tmp_path / "thin.db", [("news_mdo", "2026-12-10", (NOW - timedelta(hours=20)).isoformat())])
    row = next(item for item in coverage(db)["rows"] if item["source"] == "news_mdo")
    assert row["ruler"] == "global-floor"
    assert row["verdict"] == "STALE-HEAD", "no evidence means the conservative verdict, not a kinder one"


def test_the_check_can_be_proved_to_go_red(tmp_path: Path):
    """An instrument that is always green is not an instrument.

    `prove_red` ages one source on a **copy** and requires the verdict to flip. Without this, "all OK" is a belief
    about the code rather than a measurement of the ledger.
    """
    from tools.ops.verification_coverage import prove_red

    connection = sqlite3.connect(tmp_path / "r.db")
    connection.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, source_published_at TEXT,"
                       " event_date TEXT, first_detected_at TEXT, last_verified_at TEXT)")
    for index in range(4):
        day = (NOW - timedelta(days=index + 1)).isoformat()
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"e{index}", "busy", day, day, day, (NOW - timedelta(hours=1)).isoformat()))
    connection.commit()
    connection.close()

    result = prove_red(str(tmp_path / "r.db"), days=40)
    assert result["source"] == "busy"
    assert result["before"] == "OK"
    assert result["after"] == "STALE-HEAD"
    assert result["flipped"] is True


def test_prove_red_does_not_touch_the_source_ledger(tmp_path: Path):
    from tools.ops.verification_coverage import prove_red

    db = _db(tmp_path / "keep.db", [("keep", "2026-12-10", (NOW - timedelta(hours=1)).isoformat())])
    before = sqlite3.connect(db).execute("SELECT last_verified_at FROM intel_event").fetchone()[0]
    prove_red(db, days=40)
    after = sqlite3.connect(db).execute("SELECT last_verified_at FROM intel_event").fetchone()[0]
    assert before == after, "the proof runs on a copy"
