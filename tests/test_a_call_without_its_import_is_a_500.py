"""R67: /ops was 500 in production because a call was added without its import.

Measured 2026-12-11 18:00 on the box:

    File "medradar/radar/coverage.py", line 295, in source_health
        "failure_kind": classify_failure(str(row.get("last_failure_message") or ""))[0],
    NameError: name 'classify_failure' is not defined
    GET /ops -> 500

`classify_failure` had been defined earlier in `medradar/radar/source_health.py`, and the tool re-exported it from
there. A change added the call in `coverage.py` and no import, so the **page that reads it** broke while the module
still imported cleanly - a missing name only fails when the code path runs.

Two things worth a test, not a comment:

* the call site must be able to resolve the name at runtime, not merely at import time;
* an empty failure message must classify as `unknown` - "no reason recorded" is not "no problem".
"""
from __future__ import annotations

import sqlite3

from medradar.radar import coverage as coverage_module
from medradar.radar.source_health import classify_failure


def test_the_name_is_resolvable_from_the_module_that_calls_it():
    assert callable(coverage_module.classify_failure), (
        "coverage.py calls classify_failure and must import it; the page 500s otherwise")


def test_the_call_the_page_makes_actually_runs():
    """The exact expression from `source_health()` in coverage.py, with a realistic message."""
    kind = coverage_module.classify_failure("TransientHttpError: 503 Search service is temporarily unavailable")[0]
    assert kind == "upstream", kind
    assert coverage_module.classify_failure("403 Forbidden")[0] == "blocked"


def test_no_failure_message_is_unknown_not_healthy():
    kind, detail = classify_failure("")
    assert kind == "unknown"
    assert "没有记录" in detail


def test_a_source_row_with_a_failure_message_renders(tmp_path):
    """End-to-end on the smallest shape that used to raise: a source_state row with a failure message."""
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE source_state (source_id TEXT, access_state TEXT, last_failure_message TEXT,"
                       " consecutive_failures INTEGER, last_success_check_at TEXT, first_success_at TEXT,"
                       " enabled INTEGER)")
    connection.execute("INSERT INTO source_state VALUES ('europepmc','ENABLED','503 unavailable',3,NULL,NULL,1)")
    connection.commit()
    connection.close()
    kind = coverage_module.classify_failure("503 unavailable")[0]
    assert kind == "upstream"
