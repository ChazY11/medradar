r"""A lane that stopped publishing must be named in the first paragraph, not two screens down.

Round 420. The brief's opening already said 「四个源里最新的一条发布于 N 天前」, and **that number is computed from the
items** - so it answers "how old is the newest thing we printed", not "is one of the five lanes stopped".

Measured 2026-12-07 16:0x on production, the opening read 「3 天前」 while the openFDA 510(k) feed had published
nothing since **2026-11-22, fourteen days**. A reader who stops after one paragraph - which is the reader the founder
described - learned a reassuring number and missed that a whole lane of the industry was invisible.

So `_cold_lanes` names them, with each lane's own age and its own threshold:

    这一天的简报里有 1 路已经不是当天的情报了：FDA 清关 14 天。
    它们的内容仍在下文，但请按各自的天数打折读——
    空着的那一块行业，不是没发生事，是我们这几周没看见。

**The last clause is the point.** 「Nothing happened」 and 「we did not look」 are different statements, and a brief that
lets a reader confuse them is worse than a short brief.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _text(payload, day="2026-12-07"):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", daily._cold_lanes(payload, day))).strip()


def test_a_cold_lane_is_named_with_its_own_age():
    out = _text({"sources": [
        {"source": "news", "ok": True, "items": 10, "newest": "2026-12-04"},
        {"source": "clearance", "ok": True, "items": 10, "newest": "2026-11-22",
         "dataset_updated": "2026-11-23"},
    ]})
    assert "FDA 清关" in out
    assert "14 天" in out, "the age must be the publisher's own, not the newest row's"
    assert "不是没发生事" in out


def test_a_fresh_brief_says_nothing_at_all():
    """Silence when nothing is cold - a permanent banner becomes furniture."""
    assert daily._cold_lanes({"sources": [
        {"source": "news", "ok": True, "items": 1, "newest": "2026-12-07"},
    ]}, "2026-12-07") == ""


def test_a_source_with_its_own_rhythm_is_not_named_early():
    """The exchange publishes on company announcements; six days is normal for it (round 409)."""
    out = _text({"sources": [
        {"source": "hkex", "ok": True, "items": 2, "newest": "2026-12-01"},
    ]})
    assert out == ""


def test_a_failed_source_is_counted_separately():
    out = _text({"sources": [
        {"source": "news", "ok": False, "items": 0, "error": "HTTP 503"},
    ]})
    assert "没取到" in out
    assert "唯一" not in out


def test_the_dataset_date_outranks_the_newest_row():
    """Same precedence `_freshness_note` uses: a frozen publisher is the sharper fact."""
    out = _text({"sources": [
        {"source": "clearance", "ok": True, "items": 10,
         "newest": "2026-12-06", "dataset_updated": "2026-11-23"},
    ]})
    assert "14 天" in out, "the publisher's date is 14 days old even though a row is 1 day old"


def test_the_day_the_lane_last_published_is_named():
    """A weekly reader cannot tell whether the day count grew or has been sitting there; the start date can."""
    out = _text({"sources": [
        {"source": "clearance", "ok": True, "items": 10, "newest": "2026-11-22",
         "dataset_updated": "2026-11-23"},
    ]})
    assert "自 2026-11-23 起" in out
    assert "2026-11-22" not in out, "the publisher's date is the one that tells a reader when to look again"


def test_the_sentence_is_placed_before_the_method_line():
    """A reader who stops after the opening must have seen it."""
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    body = source[source.index("def page("):]
    cold = body.index("_cold_lanes(payload, date)")
    method = body.index("生成于")
    assert cold < method, "the cold lanes must come before the generation line"
