"""The baseline file declared a measurement rule the instrument does not implement.

Found 2026-12-20, on the sample the whole missed-detection baseline is quoted from:

    "match_rule": {"window_before_days": 90, "window_after_days": 540,
                   "how": "... 取最早一条的 first_observed_at 与事件日期之差作为发现时延（正数=晚于事件）。"}

Three statements there are no longer true of `tools/ops/recall_baseline.py`:

* **a window** — the tool matches **corpus-wide** (`match_scope: "corpus-wide"`). A window around the sample date
  excludes every backfilled recall by construction, because a 2021 recall carries a 2021 `event_at` and a 2026
  `first_observed_at` (measured in R20: 0 of 10 found that way);
* **90 before / 540 after** — the only time test is `SAME_EVENT_DAYS = 90`, and it is **symmetric**: wider on the
  late side would have counted a 2026 recall as the 2024 acquisition it is not, which is the exact confusion the
  discovery-rate split exists to prevent (R20: keyword coverage 8/10 vs same event 1/10);
* **"earliest hit, minus the event date"** — latency is **disclosure → discovery from the row's own public date**
  (`published_at` → `first_observed_at` for observations, `event_date` → `first_detected_at` for intel events),
  and rows with no usable date carry no number at all.

Nothing caught the drift because the tool never reads `match_rule` — it is a claim to the reader, not an input.
So the claim is pinned to the code here: the declared threshold must be the constant the tool applies, and the
declared match must not promise a window the tool does not apply. These tests read the real sample file.
"""
from __future__ import annotations

import json
from pathlib import Path

from tools.ops.recall_baseline import SAME_EVENT_DAYS

_BASELINE = Path(__file__).resolve().parents[1] / "docs" / "radar" / "RECALL_BASELINE_V0.json"


def _rule() -> dict:
    return json.loads(_BASELINE.read_text(encoding="utf-8"))["match_rule"]


def _text() -> str:
    return json.dumps(_rule(), ensure_ascii=False)


def test_the_declared_same_event_threshold_is_the_constant_the_tool_applies():
    assert _rule()["same_event_days"] == SAME_EVENT_DAYS


def test_the_sample_does_not_declare_a_window_the_tool_does_not_apply():
    rule = _rule()
    assert rule["scope"] == "corpus-wide"
    for absent in ("window_before_days", "window_after_days"):
        assert absent not in rule, f"{absent} is declared but the tool applies no window"


def test_the_declared_latency_reads_the_rows_own_public_date_not_the_sample_date():
    latency = _rule()["latency"]
    for field in ("published_at", "first_observed_at", "event_date", "first_detected_at"):
        assert field in latency, f"the declared latency rule never names {field}"
    assert "样本里手写" in latency or "记录自己的公开日期" in latency, (
        "the declared latency rule has to say it does not subtract the sample's hand-entered date")


def test_the_declared_world_date_is_the_field_the_tool_reads():
    world_date = _rule()["world_date"]
    assert "event_at" in world_date and "published_at" in world_date, (
        "observations take event_at, falling back to published_at - the declaration must name both")
    assert "event_date" in world_date, "intel events take event_date"


def test_the_declaration_says_the_tool_does_not_read_it():
    """The drift was silent because `match_rule` is prose to the reader and never an input to the code."""
    assert "不读 match_rule" in _text() or "declared_by_the_tool" in _rule()
