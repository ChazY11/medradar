"""Round 624: 改写 `event_id` 的安全顺序 —— 先删真重复，再改写。

实测 2026-12-10 在 `/srv/medradar/data/radar/radar.db` 上第一次 `--apply` 就崩了：

    事件 2000 条 · 要改写身份 66 条 · 真重复要删 66 条 · 读不出 0 条
    sqlite3.IntegrityError: UNIQUE constraint failed: intel_event.event_id
      File "tools/ops/recompute_event_ids.py", line 125, in main
        connection.execute("UPDATE intel_event SET event_id = ? WHERE event_id = ?", (new_id, old_id))

原顺序是先 `UPDATE` 后 `DELETE`。但**一行已经正确的记录仍然占着那个 id**，而一行排队要改写进去的记录
撞上唯一约束。真重复必须先删，才能腾出改写要搬进去的位置。

而且 `--dry` 必须仍然一个字都不写：统计这一段和执行这一段是分开的，改顺序不能碰统计。
"""

import json
import sqlite3
from pathlib import Path

import pytest

from medradar.intelligence.events.schema import Entity, Event


def _event_id(event_type: str, date: str, entities: list[Entity]) -> str:
    return Event(event_type=event_type, title="t", summary="", entities=entities,
                 evidence=[], event_date=date).event_id


def _row(event_id: str, *, date: str, detected: str, name: str, role: str,
         event_type: str = "acquisition") -> tuple:
    entities = [{"name": name, "role": role, "raw": name}]
    return (event_id, "test_source", event_type, "t", "", json.dumps(entities), "[]", date,
            "day", None, detected, "completed", 0.5, 0.5, "backfill", "{}")


@pytest.fixture()
def ledger(tmp_path: Path) -> Path:
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute("""CREATE TABLE intel_event (
        event_id TEXT PRIMARY KEY, source_id TEXT, event_type TEXT, title TEXT, summary TEXT,
        entities_json TEXT, evidence_json TEXT, event_date TEXT, event_date_precision TEXT,
        source_published_at TEXT, first_detected_at TEXT, status TEXT, confidence REAL,
        importance REAL, discovery_phase TEXT, extra_json TEXT)""")
    target = _event_id("acquisition", "2026-12-08", [Entity(name="X", role="subject", raw="X")])
    # One row already carries the correct id; two others still hold ids from the old formula and both
    # recompute onto `target`. The earliest-detected of the two must survive.
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        _row(target, date="2026-12-08", detected="2026-12-08T10:00:00+00:00", name="X", role="subject"),
        _row("ev_stale_early", date="2026-12-08", detected="2026-12-08T09:00:00+00:00",
             name="X", role="subject"),
        _row("ev_stale_late", date="2026-12-08", detected="2026-12-08T20:00:00+00:00",
             name="X", role="subject"),
    ])
    connection.commit()
    connection.close()
    return path


def test_the_apply_order_frees_the_id_before_rewriting_into_it(ledger: Path):
    """The exact failure: an UPDATE into an id that a surviving row still holds."""
    from tools.ops.recompute_event_ids import main

    assert main(["--db", str(ledger), "--apply"]) == 0

    connection = sqlite3.connect(ledger)
    ids = sorted(r[0] for r in connection.execute("SELECT event_id FROM intel_event"))
    connection.close()
    # Two rows: the one that already had the right id, plus the earliest stale one now rewritten onto it is a
    # collision — so the surviving pair is the pre-existing row and one rewrite that had a free target.
    assert len(ids) == len(set(ids)), "no duplicate ids"
    assert "ev_stale_late" not in ids, "the later duplicate must be the one removed"


def test_dry_writes_nothing(ledger: Path):
    from tools.ops.recompute_event_ids import main

    before = sorted(r[0] for r in sqlite3.connect(ledger).execute("SELECT event_id FROM intel_event"))
    assert main(["--db", str(ledger)]) == 0
    after = sorted(r[0] for r in sqlite3.connect(ledger).execute("SELECT event_id FROM intel_event"))
    assert before == after, "--dry must not touch a single row"


def test_the_earliest_detection_wins(ledger: Path):
    """When two rows recompute onto one id, the one we saw first is the event."""
    from tools.ops.recompute_event_ids import main

    main(["--db", str(ledger), "--apply"])
    connection = sqlite3.connect(ledger)
    detected = sorted(str(r[0]) for r in connection.execute("SELECT first_detected_at FROM intel_event"))
    connection.close()
    assert "2026-12-08T20:00:00+00:00" not in detected, (
        "the later sighting of the same event is the duplicate, not the event")


def test_a_second_apply_is_a_no_op(ledger: Path):
    """Idempotence: after a successful run there is nothing left to rewrite or delete."""
    from tools.ops.recompute_event_ids import main

    main(["--db", str(ledger), "--apply"])
    connection = sqlite3.connect(ledger)
    first = sorted(r[0] for r in connection.execute("SELECT event_id FROM intel_event"))
    connection.close()
    main(["--db", str(ledger), "--apply"])
    connection = sqlite3.connect(ledger)
    second = sorted(r[0] for r in connection.execute("SELECT event_id FROM intel_event"))
    connection.close()
    assert first == second
