"""The baseline JSON declares the matching rule in prose; the tool implements it.

That sentence drifted. `docs/radar/RECALL_BASELINE_V0.json` → `match_rule` still declared
`window_before_days: 90` / `window_after_days: 540` and described latency as
「first_observed_at 与事件日期之差」 long after `search` had stopped applying a window (it reads the
whole corpus) and had started measuring disclosure → discovery from the row's own `published_at`.
The tool never reads `match_rule`, so nothing caught the drift - a reader who trusted the file got a
statement about a query the code does not run.

These tests read the file and compare it with the code: the constants, the columns the latency is
built from, and the absence of a window. They also pin that the sample file's ten rows are all
searchable, so the `sample_date_invalid` / `sample_words_invalid` paths stay for broken input rather
than for the shipped file.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import SAME_EVENT_DAYS, _parse_or_none, _word_lists, run

_BASELINE = Path(__file__).resolve().parent.parent / "docs" / "radar" / "RECALL_BASELINE_V0.json"


def _declared() -> dict:
    return json.loads(_BASELINE.read_text(encoding="utf-8"))["match_rule"]


def test_the_file_declares_no_window_because_the_query_applies_none():
    rule = _declared()
    assert "window_before_days" not in rule
    assert "window_after_days" not in rule
    assert rule["scope"] == "corpus-wide"


def test_the_declared_same_event_days_is_the_constant_the_code_uses():
    assert _declared()["same_event_days"] == SAME_EVENT_DAYS


def test_every_column_the_latency_is_built_from_is_named_in_the_declared_rule():
    """`published_at` → `event_at` → observation; `source_published_at` → `event_date` → intel event."""
    rule = _declared()
    disclosed = rule["disclosed"]
    for column in ("published_at", "event_at", "source_published_at", "event_date"):
        assert column in disclosed, f"{column} is read by search() but the file does not say so"
    world = rule["world_date"]
    assert "event_at" in world and "published_at" in world
    latency = rule["latency"]
    assert "first_observed_at" in latency and "first_detected_at" in latency
    assert "null" in latency, "the rule has to say what happens when there is no usable date"


def test_the_declared_scope_is_what_the_report_prints(tmp_path: Path):
    """The file and the report's own JSON say the same thing, so neither can drift alone."""
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(
        "CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,"
        " first_observed_at TEXT, event_at TEXT, published_at TEXT);"
        "CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,"
        " first_detected_at TEXT, event_date TEXT);")
    connection.execute(
        "INSERT INTO observation VALUES ('obs-1','openfda_recall','Masimo Rad-97 recall',"
        " '2024-02-25T00:00:00Z','2024-02-20T00:00:00Z','2024-02-20T00:00:00Z')")
    connection.commit()
    connection.close()

    report = run(str(db), str(_BASELINE))
    assert report["match_scope"] == _declared()["scope"]
    assert report["same_event_days"] == _declared()["same_event_days"]


def test_the_declared_duplicate_rule_names_the_earliest_observation():
    """Several rows can be the same event; the file has to say which one carries the latency.

    `search` now takes the earliest observed same-event row (`tests/test_recall_baseline_earliest_observation_wins.py`
    follows the behaviour). The declaration has to name both clocks and the tie-break, or a reader trusting the
    file would still think the row nearest the sample date wins - the rule that printed 696.0 天 for a 3.0-day discovery
    discovery.
    """
    rule = _declared()
    duplicates = rule.get("duplicates")
    assert duplicates, "the file no longer declares how duplicate rows of the same event are chosen"
    assert "first_observed_at" in duplicates and "first_detected_at" in duplicates
    assert "最早" in duplicates, "the rule has to say earliest observation, not nearest world date"
    assert "same_event_days" in duplicates, "the other-event exclusion is part of the rule"


def test_all_ten_sample_rows_are_searchable_and_dated():
    """A broken row is skipped with its id, but the shipped sample must not need that path."""
    baseline = json.loads(_BASELINE.read_text(encoding="utf-8"))
    events = baseline["events"]
    assert len(events) == 10
    for event in events:
        company, product, problem = _word_lists(event)
        assert problem is None, f"{event.get('id')}: {problem}"
        assert company and product
        assert _parse_or_none(event.get("date")) is not None, f"{event.get('id')} has no usable date"
        assert event.get("kind") and event.get("what")
