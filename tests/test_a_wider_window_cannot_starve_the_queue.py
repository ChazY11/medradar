"""R63: the filter ran after the LIMIT, so a wider window returned *fewer* candidates.

Measured on the production ledger 2026-12-11:

```
candidates(days=14, limit=20) -> 3
candidates(days=30, limit=20) -> 20
candidates(days=90, limit=20) -> 0      <- more history, no candidates
```

The old code fetched `limit * 6` rows ordered by `importance DESC, first_detected_at DESC` and then dropped rows whose
title/entities/evidence carried no submission number (K###### / P######). Over 90 days the head of that ordering is
dominated by high-importance patents and procurement awards, none of which name a submission - so the head contained
nothing usable.

This is why the L3 queue had been empty for ~30 rounds: the timer asked for 14 days (3 candidates, all already
researched), and widening the window would have made it worse, not better.

The invariant worth keeping: **a bigger window can only add candidates, never remove them.**
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.research_tasks import candidates

NOW = datetime.now(timezone.utc)


def _ledger(path: Path) -> str:
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, event_date TEXT,"
        " first_detected_at TEXT, importance REAL, confidence REAL, entities_json TEXT, evidence_json TEXT,"
        " source_id TEXT)")
    rows = []
    # 12 high-importance events with no submission number, all *recent* (so they order first at any window)
    for index in range(12):
        day = (NOW - timedelta(days=1)).isoformat()
        rows.append((f"p{index}", "patent", f"Patent filing {index}", "", day, day, 1.0, 0.9,
                     json.dumps([]), json.dumps([]), "uspto_patents"))
    # 3 device events that do name a submission, older (they sort behind the patents)
    for index in range(3):
        day = (NOW - timedelta(days=40 + index)).isoformat()
        rows.append((f"d{index}", "regulatory_approval", f"Acme gets PMA P01000{index} approval", "", day, day,
                     0.5, 0.9, json.dumps([]), json.dumps([]), "openfda_pma"))
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    connection.commit()
    connection.close()
    return str(path)


def test_a_wider_window_never_yields_fewer_candidates(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db")
    narrow = candidates(db, limit=20, since_days=14)
    wide = candidates(db, limit=20, since_days=90)
    assert len(wide) >= len(narrow), f"narrow={len(narrow)} wide={len(wide)}"
    assert len(wide) == 3, wide


def test_the_un_subjectable_head_does_not_hide_the_candidates(tmp_path: Path):
    """The exact production shape: a head full of patents in front of the device events."""
    db = _ledger(tmp_path / "radar.db")
    found = candidates(db, limit=3, since_days=90)
    assert [row["subject"] for row in found] == ["P010000", "P010001", "P010002"]


def test_the_limit_is_honoured_after_paging(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db")
    assert len(candidates(db, limit=2, since_days=90)) == 2
    assert len(candidates(db, limit=10, since_days=90)) == 3
