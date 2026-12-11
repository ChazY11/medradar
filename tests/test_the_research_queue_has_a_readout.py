"""R64: L3 needs a readout, because "empty queue" and "broken queue" looked identical on /ops.

The `/ops` L3 card rendered **only when reports existed**. An empty queue therefore produced no card at all - which is
indistinguishable from a healthy page, and is why the queue could sit empty for ~30 rounds without the page saying so.

Measured 2026-12-11 after the window/paging fix: `DONE 34 · PENDING 13 · reports 34`, one pass consuming 4 (the
worker's `--limit 4`), so ~8 reports/hour.

Three rules the readout has to keep:

* an empty queue is stated as **「队列已空：没有待研究主体」**, not as silence;
* a queue that grows while nothing is produced says so (**「队列在涨，研究没有在跑」**);
* an unreadable reports table prints a reason, never `0` - a zero that looks healthy is the exact failure this file
  exists to prevent.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.research_readout import block, summary

NOW = datetime.now(timezone.utc)


def _db(path: Path, *, tasks: dict[str, int], reports: list[float]) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE research_task (task_id TEXT, state TEXT)")
    connection.execute("CREATE TABLE research_report (report_id TEXT, subject TEXT, generated_at TEXT,"
                       " facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    for state, count in tasks.items():
        for index in range(count):
            connection.execute("INSERT INTO research_task VALUES (?,?)", (f"{state}{index}", state))
    for hours_ago in reports:
        moment = (NOW - timedelta(hours=hours_ago)).isoformat(timespec="seconds")
        connection.execute("INSERT INTO research_report VALUES (?,?,?,?,?,?)",
                           (f"r{hours_ago}", "P010031", moment, 5, 6, 3))
    connection.commit()
    connection.close()
    return str(path)


def test_a_pending_queue_states_the_drain_estimate(tmp_path: Path):
    db = _db(tmp_path / "r.db", tasks={"DONE": 30, "PENDING": 13},
             reports=[0.5, 1.5, 2.5, 3.5])
    data = summary(db, hours=6)
    assert data["pending"] == 13
    assert data["reports"] == 4
    assert data["recent"] == 4
    assert data["reports_per_hour"] is not None
    text = block(db)
    assert "PENDING 13" in text
    assert "排空约" in text


def test_an_empty_queue_says_it_is_empty(tmp_path: Path):
    db = _db(tmp_path / "r.db", tasks={"DONE": 30}, reports=[2.0])
    text = block(db)
    assert "队列已空" in text, text


def test_a_growing_queue_with_no_output_says_so(tmp_path: Path):
    """The failure mode that hid for thirty rounds: depth rising, production zero."""
    db = _db(tmp_path / "r.db", tasks={"PENDING": 9}, reports=[100.0])
    text = block(db)
    assert "队列在涨" in text, text


def test_an_unreadable_reports_table_is_not_zero(tmp_path: Path):
    connection = sqlite3.connect(tmp_path / "r.db")
    connection.execute("CREATE TABLE research_task (task_id TEXT, state TEXT)")
    connection.execute("INSERT INTO research_task VALUES ('a','PENDING')")
    connection.commit()
    connection.close()
    text = block(str(tmp_path / "r.db"))
    assert "读不出来" in text
    assert "（不是 0 份）" in text, "the reason must say a zero is not being claimed"
