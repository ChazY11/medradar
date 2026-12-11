"""R49: a coverage verdict says whether *we* are running; only the upstream says whether there is news.

Measured 2026-12-11, the coverage tool reported four news feeds as stale heads. Asking each feed what its own newest
item is separates three different facts that one label had been merging:

    news_medtechdive    upstream 2026-12-10T15:29   ours 2026-12-07   -> BEHIND (3 days)
    news_mdo            upstream 2026-09-17         ours 2026-09-11   -> the feed itself stopped 3 months ago
    news_prnews_health  upstream 2026-12-11T02:19   ours 2026-12-10   -> BEHIND (1 day)
    news_medcity        no feed configured                            -> orphan: nothing produces it

So only two of the four are ours to fix. Tightening the staleness rule (R48) could never have told them apart - it
answers "did our scanner run", which was never the question.

These tests drive `check()` with a fake feed list so no network is touched, and pin the verdicts that make the
difference visible: BEHIND, LEVEL, FEED-QUIET via LEVEL with an old upstream, NEVER-STORED, and orphans.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.ops import feed_head_check

NOW = datetime.now(timezone.utc)


def _db(path: Path, rows: list[tuple[str, str]]) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE intel_event (source_id TEXT, source_published_at TEXT, event_date TEXT)")
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?)",
                           [(source, day, day) for source, day in rows])
    connection.commit()
    connection.close()
    return str(path)


def test_a_feed_newer_than_us_is_behind(tmp_path: Path, monkeypatch):
    db = _db(tmp_path / "r.db", [("feed_a", (NOW - timedelta(days=3)).isoformat())])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [{"published": NOW.isoformat()}])
    report = feed_head_check.check(db, feeds={"feed_a": "http://x"})
    assert report["rows"][0]["verdict"] == "BEHIND"
    assert report["behind"] == ["feed_a"]


def test_our_head_level_with_the_feed_is_level(tmp_path: Path, monkeypatch):
    db = _db(tmp_path / "r.db", [("feed_a", (NOW - timedelta(hours=2)).isoformat())])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [{"published": NOW.isoformat()}])
    assert feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]["verdict"] == "LEVEL"


def test_a_dead_feed_is_reported_as_both_behind_and_old(tmp_path: Path, monkeypatch):
    """news_mdo: newest item 2026-09-17, ours 2026-09-11.

    Two orthogonal facts, both true: we *are* six days behind that feed's newest item, and that newest item is three
    months old. One label cannot say both, so the verdict stays BEHIND (actionable: we missed an item) and
    eed_age_hours explains why the gap is small in absolute terms.
    """
    old = (NOW - timedelta(days=85)).isoformat()
    db = _db(tmp_path / "r.db", [("feed_a", (NOW - timedelta(days=91)).isoformat())])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [{"published": old}])
    row = feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]
    assert row["verdict"] == "BEHIND", "we did miss that feed's newest item"
    assert row["behind_hours"] > 100
    assert row["feed_age_hours"] > 2000, "and the feed itself has been dead for months"


def test_a_source_we_never_stored_is_distinguished(tmp_path: Path, monkeypatch):
    db = _db(tmp_path / "r.db", [])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [{"published": NOW.isoformat()}])
    assert feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]["verdict"] == "NEVER-STORED"


def test_an_unreachable_feed_is_a_result_not_a_crash(tmp_path: Path, monkeypatch):
    db = _db(tmp_path / "r.db", [("feed_a", NOW.isoformat())])

    def boom(source: str, url: str, timeout: float = 45.0):
        raise TimeoutError("upstream did not answer")

    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed", boom)
    report = feed_head_check.check(db, feeds={"feed_a": "http://x"})
    assert report["rows"][0]["verdict"] == "UNREACHABLE"
    assert report["unreachable"] == ["feed_a"]


def test_a_news_source_with_no_feed_is_an_orphan(tmp_path: Path, monkeypatch):
    """news_medcity has events and no adapter: not stale, unwatched by construction."""
    db = _db(tmp_path / "r.db", [("news_medcity", (NOW - timedelta(days=8)).isoformat()),
                                 ("news_other", NOW.isoformat())])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [])
    report = feed_head_check.check(db, feeds={"news_real": "http://x"})
    assert "news_medcity" in report["orphans"]
    assert "news_other" in report["orphans"]


def test_an_rfc822_date_is_parsed(tmp_path: Path, monkeypatch):
    """RSS feeds still emit `Sun, 07 Dec 2026 10:19:00 +0000`; unparsed dates would read as no-dates."""
    db = _db(tmp_path / "r.db", [("feed_a", (NOW - timedelta(days=1)).isoformat())])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [
                            {"published": "Fri, 11 Dec 2026 02:19:00 +0000"}])
    row = feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]
    assert row["verdict"] in ("BEHIND", "LEVEL"), row
    assert row["upstream_newest"].startswith("2026-12-11")


def test_both_feed_registries_are_read(tmp_path: Path):
    """news_medtechdive comes from news_rss; news_mpo/news_odt/news_devicetalks from rss_media.

    The first version read only the first registry and called the second lane "orphans with no adapter" - four
    working feeds reported as unwatched.
    """
    feeds = feed_head_check.all_feeds()
    for source in ("news_prnews_health", "news_mdo", "news_medtechdive",
                   "news_mpo", "news_odt", "news_devicetalks"):
        assert source in feeds, f"{source} is configured and must be covered"
        assert feeds[source].startswith("http")
