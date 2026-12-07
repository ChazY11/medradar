r"""A frozen publisher and a slow reader are different diagnoses, and the page must say which.

Round 408. Round 407 put each source's own newest publication beside its row count, which made the openFDA lane
visible as `15 天前`. Visible is not the same as diagnosed: fifteen days of silence could mean we asked for the wrong
window, or that the publisher stopped. Measured 2026-12-07, one query settled it:

    openFDA meta.last_updated:  2026-11-23     (the brief ran on 2026-12-07, fourteen days later)
    decisions per day:
        11-16  10     11-23   0
        11-17  15     11-24   0
        11-18  17     ...     0
        11-19  13
        11-20  26     12-07   0

**Ten to twenty-six decisions every weekday, one on each weekend day, then zero on every day from 11-23 onward.**
That is upstream frozen, not a window we got wrong. No amount of polling changes it, and an operator who reads 「wait,
it will catch up」 on that lane is reading the wrong instruction.

So the source now records `meta.last_updated` and the page prefers it over the newest row:

    FDA 清关  ✓ 10 条 · 发布方自己最后更新 2026-11-23（14 天前）——是上游停了，不是我们没读
    港交所    ✓  2 条 · 最新 2026-12-01（6 天前，这一路已经不是当天的情报了）
    临床试验  ✓ 10 条 · 最新 2026-12-07（就是这一天）

The middle row is the other diagnosis and keeps its own wording: that source publishes on its own schedule, so it is
behind but alive. **Two different sentences for two different causes, because a reader acts differently on each.**
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _collector():
    spec = importlib.util.spec_from_file_location("dc_dataset", ROOT / "tools" / "daily_collect.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["dc_dataset"] = module
    spec.loader.exec_module(module)
    return module


def _text(payload, day="2026-12-07"):
    html = daily._sources_block({"sources": payload}, day)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_a_frozen_publisher_is_named_as_the_publisher():
    out = _text([{"source": "clearance", "ok": True, "items": 10,
                  "newest": "2026-11-22", "dataset_updated": "2026-11-23"}])
    assert "发布方自己最后更新 2026-11-23" in out
    assert "是上游停了，不是我们没读" in out


def test_a_slow_publisher_keeps_its_own_wording():
    """Behind but alive gets one sentence; frozen upstream gets another. The two causes need different wording.

    Round 409 corrected the subject: this test used to assert that the exchange at six days was called 「已经不是当天
    的情报了」, which was the false alarm - measured 2026-12-07 the exchange produced three rows across thirty days and
    publishes on company announcements, so six days is normal. `news` is the lane that genuinely keeps a weekday beat,
    so it carries the assertion now, and the exchange case moved to `test_each_source_has_its_own_rhythm.py` where it
    proves the opposite.
    """
    out = _text([{"source": "news", "ok": True, "items": 10, "newest": "2026-12-01"}])
    assert "这一路已经不是当天的情报了" in out
    assert "上游停了" not in out


def test_a_fresh_dataset_is_not_called_frozen():
    out = _text([{"source": "clearance", "ok": True, "items": 10,
                  "newest": "2026-12-06", "dataset_updated": "2026-12-06"}])
    assert "上游停了" not in out


def test_the_collector_reads_the_publishers_dataset_date():
    module = _collector()
    rows = module.source_openfda_510k("2026-12-07")
    assert rows, "the lane must still return rows - it is frozen, not empty"
    # Round 432. **It moved, and this assertion is how we found out.** The lane was frozen at `2026-11-23` from
    # 2026-11-23 until 2026-12-07; on 2026-12-08 the upstream reported `meta.last_updated: 2026-11-30` and the newest
    # 510(k) decision in the feed is `2026-11-29` (ten rows in the 2026-12-08 brief). So openFDA resumed, and the
    # sentence 「自 2026-11-23 起 14 天」 moved to 「自 2026-11-30 起」 without anyone editing it - which is what round
    # 422 built it to do.
    #
    # The rule the original comment states still holds and is why this is a pin rather than a wildcard: a hard-coded
    # date here is a tripwire. When it fails, the question is not "what is the new value" but "did the publisher
    # resume, or did our reader stop seeing what it sends".
    assert rows[0].get("dataset_updated") == "2026-11-30", (
        "openFDA's own meta.last_updated; if this moves again the dataset resumed further and the page will say so "
        "on its own")


def test_the_status_entry_carries_the_dataset_date_and_omits_it_when_unknown():
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert '"dataset_updated": _dataset_date_of(items)' in source
    assert '"dataset_updated": ""' in source, "a failed source must carry the key, not omit it"


def test_an_unknown_dataset_date_falls_back_to_the_newest_row():
    """A source that reports no dataset date must keep the round-407 behaviour, not lose its freshness line."""
    out = _text([{"source": "trial", "ok": True, "items": 10, "newest": "2026-12-07"}])
    assert "就是这一天" in out
