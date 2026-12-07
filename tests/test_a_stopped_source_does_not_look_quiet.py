r"""A source that stopped publishing must not look like a source with nothing to say.

Round 406–407. The brief's source table reported `✓ N 条` for every lane that answered. Measured 2026-12-07, that
answered one question and not the other:

    openFDA 510(k) feed, newest decision_date:  2026-11-22   (fifteen days before the brief)
    rows it handed back:                        10
    what the table showed:                      ✓ 10 条

So a lane that had published nothing for two weeks appeared healthy beside four live ones, and the brief printed its
rows as if they were current. The figure beside each source is now **its own newest publication date**, which is the
fact that separates a quiet source from a stopped one.

The page, rendered from a payload with four different freshness states:

    行业媒体     ✓ 10 条 · 最新 2026-12-04（3 天前）
    FDA 清关     ✓ 10 条 · 最新 2026-11-22（15 天前，这一路已经不是当天的情报了）
    临床试验注册 ✓ 10 条 · 最新 2026-12-07（就是这一天）
    SEC 申报     ✓ 4 条                                   <- no date, so nothing is claimed

**The last row is the important one.** An entry whose date could not be read says nothing about freshness. That is a
different statement from "it is fresh", and dressing it as one would be the same defect in the opposite direction.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402
import importlib.util  # noqa: E402


def _collector():
    spec = importlib.util.spec_from_file_location("dc_freshness", ROOT / "tools" / "daily_collect.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["dc_freshness"] = module
    spec.loader.exec_module(module)
    return module


def _payload(**entries):
    return {"sources": [dict({"ok": True, "items": 10}, **entry) for entry in entries["rows"]]}


def test_a_stale_source_is_called_stale_and_a_fresh_one_is_not():
    html = daily._sources_block(_payload(rows=[
        {"source": "clearance", "newest": "2026-11-22"},
        {"source": "trial", "newest": "2026-12-07"},
    ]), "2026-12-07")
    assert "15 天前" in html
    assert "这一路已经不是当天的情报了" in html
    # The fresh row must not carry the warning: a fixed label on both is the defect this replaces.
    fresh = html.split("临床试验注册")[1]
    assert "已经不是当天的情报了" not in fresh


def test_an_unknown_date_says_nothing_about_freshness():
    """Silence, not reassurance. An unreadable date is not a fresh source."""
    html = daily._sources_block(_payload(rows=[{"source": "filing", "newest": ""}]), "2026-12-07")
    assert "最新" not in html
    assert "天前" not in html


def test_the_threshold_matches_the_one_the_page_names():
    assert daily.STALE_SOURCE_DAYS == 3
    three = daily._freshness_note({"newest": "2026-12-04"}, "2026-12-07")
    four = daily._freshness_note({"newest": "2026-12-03"}, "2026-12-07")
    assert "已经不是当天的情报了" not in three
    assert "已经不是当天的情报了" in four


def test_the_collector_records_the_newest_publication_per_source():
    """The data layer this page reads. Without it the render above has nothing to say."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert '"newest": _newest_of(items)' in source
    assert '"newest": ""' in source, "a failed source must carry the key too, not omit it"


def test_every_source_date_format_is_read_or_refused():
    module = _collector()
    assert module._day_of("2026-11-22") == "2026-11-22"
    assert module._day_of("Wed, 02 Dec 2026 14:49:19 -0500") == "2026-12-02"
    assert module._day_of("2026-12-01") == "2026-12-01"
    # Unparseable is unknown, never guessed - the same rule the page follows.
    assert module._day_of("") == ""
    assert module._day_of("garbage") == ""
