"""One name, one number: the `/ops` latency cell and the CLI instrument must agree.

`docs/DATA_STRATEGY.md` judges this product on a single figure - the delay from public disclosure to discovery.
That figure exists twice: `medradar/radar/latency.py` prints it on `/ops`, and `tools/ops/discovery_latency.py`
prints it in a terminal. Measured 2026-12-17 on the same ledger, they disagreed:

* the CLI corrected the legacy rows written before the parser learned `SOURCE_TZ` (`hkex_news`,
  `news_prnews_health`: a naive UTC+8 time stored as UTC, -7.5 h to -7.9 h) and counted them as live, while
  `/ops` dropped them as "clock disagreements" and reported a different live median and a different `live` count;
* the CLI rounds each sample to 2 decimals before taking the median, `/ops` did not, so even without a corrected
  row the two printed medians differed by 0.01 h on ~12% of two-row samples.

Two numbers with one name is a data-truth failure regardless of which one is right. The tests below build a real
ledger and require the two to return the same `live` count and the same `live` median, and require the corrected
rows to be named on the page rather than silently folded in.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.radar.latency import block, summary
from tools.ops.discovery_latency import measure

_SCHEMA = """
CREATE TABLE intel_event (
    event_id TEXT PRIMARY KEY,
    source_id TEXT,
    source_published_at TEXT,
    event_date TEXT,
    first_detected_at TEXT,
    discovery_phase TEXT,
    title TEXT
)
"""


def _ledger(path: Path, rows: list[tuple[str, str, str, str, str, str]]) -> str:
    connection = sqlite3.connect(path)
    connection.execute(_SCHEMA)
    connection.executemany(
        "INSERT INTO intel_event VALUES (?,?,?,?,?,?,?)",
        [(f"ev_{i}", *row, "row") for i, row in enumerate(rows)],
    )
    connection.commit()
    connection.close()
    return str(path)


# The exact row measured in round 303: `hkex_news` publishes in UTC+8 without saying so, so the naive
# 2026-12-07T22:52:00 parsed against a 15:19 UTC detection reads -7.55 h. Corrected by the declared +8 offset
# it is +0.45 h, which is a real live sample.
_HKEX = ("hkex_news", "2026-12-07T22:52:00", "2026-12-07", "2026-12-07T15:19:00", "live")


def test_an_explained_negative_is_corrected_counted_and_named(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db", [
        _HKEX,
        ("hkex_news", "2026-12-08T08:00:00+00:00", "2026-12-08", "2026-12-08T10:00:00+00:00", "live"),
    ])
    data = summary(db)
    assert data["corrected_rows"] == 1
    assert data["corrected"][0]["offset_hours"] == 8
    assert data["corrected"][0]["raw_hours"] < 0
    assert data["corrected"][0]["corrected_hours"] >= 0
    # No longer a clock disagreement, and it is part of the live population rather than dropped from it.
    assert data["clock_disagreements"] == 0
    assert data["live"] == 2
    rendered = block(db)
    assert "1 条旧行按源声明时区（+8h）纠正后计入，库未改写" in rendered
    assert "发现时延" in rendered


def test_correcting_on_read_does_not_rewrite_the_ledger(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db", [_HKEX])
    summary(db)
    connection = sqlite3.connect(db)
    try:
        stored = connection.execute(
            "SELECT source_published_at FROM intel_event WHERE event_id = 'ev_0'").fetchone()[0]
    finally:
        connection.close()
    assert stored == "2026-12-07T22:52:00"


def test_the_page_and_the_instrument_report_the_same_live_median(tmp_path: Path):
    """The parity claim, on a ledger that carries a corrected row."""
    db = _ledger(tmp_path / "radar.db", [
        _HKEX,
        ("hkex_news", "2026-12-08T08:00:00+00:00", "2026-12-08", "2026-12-08T10:00:00+00:00", "live"),
        ("openfda_recall", "2026-11-01T08:00:00+00:00", "2026-11-01", "2026-12-01T08:00:00+00:00", "backfill"),
    ])
    page = summary(db)
    instrument = measure(db)
    assert page["live"] == instrument["live"]["events"]
    assert page["backfill"] == instrument["backfill"]["events"]
    assert page["live_median_hours"] == instrument["live"]["median_hours"]
    assert page["live_p90_hours"] == instrument["live"]["p90_hours"]


def test_the_two_medians_agree_when_the_samples_are_not_round_hours(tmp_path: Path):
    """The rounding rule has to match too, or the same ledger prints 2.26 and 2.27.

    1,045 s = 0.290278 h and 15,262 s = 4.239444 h: the unrounded median is 2.264861 (-> 2.26), the median of
    the 2-decimal samples is 2.265 (-> 2.27). The instrument's answer is the one quoted in
    `docs/radar/DISCOVERY_LATENCY.md`, so the page must reproduce it rather than a second, slightly different number.
    """
    db = _ledger(tmp_path / "radar.db", [
        ("openfda_recall", "2026-12-10T00:00:00+00:00", "2026-12-10", "2026-12-10T00:17:25+00:00", "live"),
        ("openfda_recall", "2026-12-10T00:00:00+00:00", "2026-12-10", "2026-12-10T04:14:22+00:00", "live"),
    ])
    page = summary(db)
    instrument = measure(db)
    assert page["live_median_hours"] == instrument["live"]["median_hours"]
    assert page["live_median_hours"] == 2.27
