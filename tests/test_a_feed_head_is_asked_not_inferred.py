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


def _item(published: str, *, title: str = "Acme Medical acquires Beta Devices") -> dict:
    """An item the deal-lead filter actually accepts, so the filtered head is comparable (R50)."""
    return {"source_id": "feed_a", "title": title, "link": "http://x/1",
            "published": published, "summary": ""}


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
                        lambda source, url, timeout=45.0: [_item(NOW.isoformat())])
    report = feed_head_check.check(db, feeds={"feed_a": "http://x"})
    assert report["rows"][0]["verdict"] == "BEHIND"
    assert report["behind"] == ["feed_a"]


def test_our_head_level_with_the_feed_is_level(tmp_path: Path, monkeypatch):
    db = _db(tmp_path / "r.db", [("feed_a", (NOW - timedelta(hours=2)).isoformat())])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [_item(NOW.isoformat())])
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
                        lambda source, url, timeout=45.0: [_item(old)])
    row = feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]
    assert row["verdict"] == "BEHIND", "we did miss that feed's newest item"
    assert row["behind_hours"] > 100
    assert row["feed_age_hours"] > 2000, "and the feed itself has been dead for months"


def test_a_source_we_never_stored_is_distinguished(tmp_path: Path, monkeypatch):
    db = _db(tmp_path / "r.db", [])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [_item(NOW.isoformat())])
    assert feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]["verdict"] == "NEVER-STORED"


def test_an_unreachable_feed_is_a_result_not_a_crash(tmp_path: Path, monkeypatch):
    db = _db(tmp_path / "r.db", [("feed_a", NOW.isoformat())])

    def boom(source: str, url: str, timeout: float = 45.0):
        raise TimeoutError("upstream did not answer")

    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed", boom)
    report = feed_head_check.check(db, feeds={"feed_a": "http://x"})
    assert report["rows"][0]["verdict"] == "UNREACHABLE"
    assert report["unreachable"] == ["feed_a"]


def test_a_news_source_with_no_feed_is_an_orphan_unless_retired(tmp_path: Path, monkeypatch):
    """`news_medcity` has events and no adapter - but that was a decision on evidence (R52), not a missing producer.

    An "orphan" label sends the next reader hunting for a bug that does not exist, so a retired source gets its own
    list and its own sentence.
    """
    db = _db(tmp_path / "r.db", [("news_medcity", (NOW - timedelta(days=8)).isoformat()),
                                 ("news_other", NOW.isoformat())])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [])
    report = feed_head_check.check(db, feeds={"news_real": "http://x"})
    assert "news_other" in report["orphans"]
    assert "news_medcity" not in report["orphans"]
    assert report["retired"] == ["news_medcity"]
    assert "器械源" in report["retired_notes"]["news_medcity"]["reason"]


def test_an_rfc822_date_is_parsed():
    """RSS still emits `Sun, 07 Dec 2026 10:19:00 +0000`. `fetch_feed` normalises it to ISO first, but this
    module must still read one if it arrives - an unparsed date reads as "no dates", which is a different claim.
    """
    moment = feed_head_check._moment("Fri, 11 Dec 2026 02:19:00 +0000")
    assert moment is not None and moment.year == 2026 and moment.month == 12 and moment.day == 11
    assert feed_head_check._moment("not a date") is None


def test_items_the_filter_rejects_are_not_counted_as_news_we_missed(tmp_path: Path, monkeypatch):
    """news_medtechdive: 10 items upstream, `lead_events` produces 0 - a deal-lead lane, not a general feed.

    Calling that BEHIND is a permanent false alarm: the lane never stores those items by design.
    """
    db = _db(tmp_path / "r.db", [("feed_a", (NOW - timedelta(days=3)).isoformat())])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [
                            _item(NOW.isoformat(), title="Startup looks to make the Cologuard of breast cancer"),
                            _item(NOW.isoformat(), title="States are writing their own playbook")])
    row = feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]
    assert row["verdict"] == "NO-MATCHING-ITEMS"
    assert row["matched"] == 0
    assert row["items"] == 2
    # 判定不再是 BEHIND；ehind_hours 仍按原始头部算出（72h），但那个数只用于解释，不用于定罪。
    assert row["verdict"] == "NO-MATCHING-ITEMS"
    assert row["raw_head_hours"] is not None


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


def test_a_media_lane_feed_is_measured_on_the_raw_head(tmp_path: Path, monkeypatch):
    """news_devicetalks/news_mpo/news_odt are stored by `rss_media`, which keeps device-relevant items.

    R50's first version measured them with the deal-lead filter and called three working feeds
    "NO-MATCHING-ITEMS" - the exact false alarm this round set out to remove.
    """
    old = (NOW - timedelta(days=20)).isoformat()
    db = _db(tmp_path / "r.db", [("news_mpo", old)])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [
                            _item(old, title="New catheter platform earns FDA clearance"),
                            _item(old, title="Supplier expands moulding capacity")])
    row = feed_head_check.check(db, feeds={"news_mpo": "http://x"})["rows"][0]
    assert row["lane"] == "media"
    assert row["verdict"] == "LEVEL", row
    assert row["behind_hours"] == 0.0


def test_the_two_lanes_are_declared_for_every_configured_feed():
    for source in feed_head_check.all_feeds():
        assert source in feed_head_check.LANE_OF_SOURCE, f"{source} has no lane, so its ruler is undefined"


def test_the_upstream_head_is_a_disclosure_time_not_a_day_bucket(tmp_path: Path, monkeypatch):
    """news_mdo publishes to the second; our `event_date` is a day.

    Reading the head off `event_date` printed `2026-09-11T00:00:00` and made the feed look like a day-precision
    source. Measured 2026-12-11: its feed carries `18:15:17+00:00`. The tool must read `source_published_at`, and
    this test fails if it ever goes back to the event_date bucket.
    """
    published = (NOW - timedelta(days=90)).replace(microsecond=0).isoformat()
    db = _db(tmp_path / "r.db", [("feed_a", published)])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [_item(published)])
    row = feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]
    assert row["upstream_newest"] is not None
    assert not row["upstream_newest"].endswith("T00:00:00"), row["upstream_newest"]
    assert row["behind_hours"] == 0.0


def test_a_feed_that_only_gives_a_date_is_labelled_as_such(tmp_path: Path, monkeypatch):
    """news_prnews_health really does emit `Fri, 11 Dec 2026 00:00:00 +0000` for some items.

    That midnight is the feed's own precision, not a lost timestamp; `head_precision` says so, so a reader is not
    left to guess whether we dropped the time.
    """
    midnight = NOW.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    db = _db(tmp_path / "r.db", [("feed_a", midnight)])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [_item(midnight)])
    row = feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]
    assert row["head_precision"] == "day"


def test_an_exact_head_is_not_labelled_coarse(tmp_path: Path, monkeypatch):
    exact = (NOW - timedelta(hours=3)).replace(microsecond=0).isoformat()
    db = _db(tmp_path / "r.db", [("feed_a", exact)])
    monkeypatch.setattr("medradar.intelligence.events.news_rss.fetch_feed",
                        lambda source, url, timeout=45.0: [_item(exact)])
    row = feed_head_check.check(db, feeds={"feed_a": "http://x"})["rows"][0]
    assert row["head_precision"] == "exact"


def test_the_feed_registry_is_importable_from_the_package():
    """A tool must not import another tool: run as a script, `sys.path` is the script's directory.

    R54 hit this exactly - `from tools.ops.feed_head_check import ...` raised inside `verification_coverage`, the
    `except` swallowed it into `{}`, and `news_mdo` fell back to a 12-hour floor while an 8-day rhythm was sitting
    one import away. Nothing errored; only the ruler was wrong.
    """
    from medradar.intelligence.events.feeds import LANE_OF_SOURCE, all_feeds

    feeds = all_feeds()
    assert "news_mdo" in feeds and LANE_OF_SOURCE["news_mdo"] == "leads"
    source = Path("tools/ops/verification_coverage.py").read_text(encoding="utf-8")
    assert "from tools.ops.feed_head_check import" not in source, "import the package, not the sibling tool"
