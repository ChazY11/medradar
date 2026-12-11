"""Event storage: one table, one protocol, shared with the analysis agent.

Why this file exists (round 115, directive 003 §13)
---------------------------------------------------
Rounds 111-114 produced real events and wrote them to **JSONL files**. That made them invisible to the ledger, to the source registry and to any other
agent: the registry could only say `CONNECTED` for SEC, because "produces events" was a fact about a file on one machine.

The database is `radar.db` — the same ledger the rest of the radar uses. Not a second database (directive §13 forbids two event stores). The table
stores the protocol as JSON for the list-shaped parts (`entities`, `evidence`) and as typed columns for everything a query needs: type, status,
dates, confidence, importance, and the **source** that produced it.

Two rules the writer enforces, because they are the difference between a store and a pile:

* **Identity is `event_id`** (`type + event_date + parties`). Re-running a scan must update, never duplicate.
* **`first_detected_at` never moves forward.** If a second source finds the same deal later, the record keeps the first time *we* saw it — that is
  the number the whole latency objective is measured with. `last_verified_at` is what moves.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

from .integrity import EventTitleSubjectMismatch, require_title_names_subject
from .schema import Event

#: 超过这个窗口才发现，就不是"实时发现"，而是回头补课。
from .window import LIVE_WINDOW_HOURS, phase_of_hours  # noqa: F401 - 判据唯一来源在 window.py




def _moment(value: object) -> datetime | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


SCHEMA = """
CREATE TABLE IF NOT EXISTS intel_event (
    event_id             TEXT PRIMARY KEY,
    event_type           TEXT NOT NULL,
    status               TEXT NOT NULL,
    title                TEXT NOT NULL,
    summary              TEXT NOT NULL DEFAULT '',
    event_date           TEXT,
    event_date_precision TEXT NOT NULL DEFAULT 'unknown',
    source_published_at  TEXT,
    first_detected_at    TEXT NOT NULL,
    last_verified_at     TEXT,
    discovery_phase      TEXT NOT NULL DEFAULT 'live',
    confidence           REAL NOT NULL DEFAULT 0,
    importance           REAL NOT NULL DEFAULT 0,
    source_id            TEXT NOT NULL DEFAULT '',
    entities_json        TEXT NOT NULL DEFAULT '[]',
    evidence_json        TEXT NOT NULL DEFAULT '[]',
    technology_tags_json TEXT NOT NULL DEFAULT '[]',
    regions_json         TEXT NOT NULL DEFAULT '[]',
    related_events_json  TEXT NOT NULL DEFAULT '[]',
    extra_json           TEXT NOT NULL DEFAULT '{}',
    updated_at           TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS intel_event_by_type ON intel_event(event_type, event_date);
CREATE INDEX IF NOT EXISTS intel_event_by_source ON intel_event(source_id, first_detected_at);
"""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class EventStore:
    """Upsert events into the radar ledger. Idempotent by `event_id`."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.path), timeout=30)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        self.connection.commit()

    # ------------------------------------------------------------------ writing
    def upsert(self, event: Event, *, source_id: str, allow_title_mismatch: bool = False) -> str:
        """Insert or merge one event. Returns `inserted` or `updated`.

        Refuses a row whose title does not name its own subject (R28). Measured 2026-12-11: 8 of 1,956 rows were
        like that because a tool rewrote `entities_json` in place and left the title behind. Refusing at the write
        path is the only fix that survives the next consumer: readers can only hide a bad row, and every later
        consumer - company comparison, recall baselines, correlation - would have to remember to hide it too.
        """
        if not allow_title_mismatch:
            require_title_names_subject(event.event_id, event.title, event.entities)
        payload = event.to_dict()
        existing = self.connection.execute(
            "SELECT event_id, first_detected_at, evidence_json, confidence, importance FROM intel_event WHERE event_id = ?",
            (payload["event_id"],),
        ).fetchone()
        now = _now()
        if existing is None:
            self.connection.execute(
                "INSERT INTO intel_event (event_id, event_type, status, title, summary, event_date, event_date_precision,"
                " source_published_at, first_detected_at, last_verified_at, discovery_phase, confidence, importance, source_id,"
                " entities_json, evidence_json, technology_tags_json, regions_json, related_events_json, extra_json, updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    payload["event_id"], payload["event_type"], payload["status"], payload["title"], payload["summary"],
                    payload["event_date"], payload["event_date_precision"], payload["source_published_at"],
                    payload["first_detected_at"], payload["last_verified_at"], payload["discovery_phase"],
                    payload["confidence"], payload["importance"], source_id,
                    json.dumps(payload["entities"], ensure_ascii=False),
                    json.dumps(payload["evidence"], ensure_ascii=False),
                    json.dumps(payload["technology_tags"], ensure_ascii=False),
                    json.dumps(payload["regions"], ensure_ascii=False),
                    json.dumps(payload["related_events"], ensure_ascii=False),
                    json.dumps(payload["extra"], ensure_ascii=False), now,
                ),
            )
            self.connection.commit()
            return "inserted"

        # 同一笔事件的第二次发现：证据并集，置信度取高，**首见时间不后移**。
        merged_evidence = _merge_json_list(existing["evidence_json"], payload["evidence"], key="url")
        self.connection.execute(
            # Round 160: `source_published_at` 必须能被修正。它原来不在 SET 里，于是第一次写进去的发布时刻永久生效——
            # 实测后果：采购车道把采集时刻当发布时刻写入，181 条事件的延迟全部恰好 12 小时；修好解析后重跑仍是旧值。
            # 规则：本次读到的就是本事实；读不到（NULL）说明源没有给出，旧值不该活得比它久。
            "UPDATE intel_event SET status=?, title=?, summary=?, event_date=COALESCE(event_date, ?),"
            " source_published_at=CASE WHEN ? IS NULL THEN NULL ELSE ? END,"
            " discovery_phase=?, last_verified_at=?, confidence=?, importance=?, evidence_json=?, related_events_json=?,"
            " extra_json=?, updated_at=? WHERE event_id=?",
            (
                payload["status"], payload["title"], payload["summary"], payload["event_date"],
                payload["source_published_at"], payload["source_published_at"],
                payload["discovery_phase"], now,
                max(float(existing["confidence"] or 0), float(payload["confidence"] or 0)),
                max(float(existing["importance"] or 0), float(payload["importance"] or 0)),
                merged_evidence,
                json.dumps(payload["related_events"], ensure_ascii=False),
                json.dumps(payload["extra"], ensure_ascii=False), now, payload["event_id"],
            ),
        )
        self.connection.commit()
        return "updated"

    def upsert_many(self, events: Iterable[Event], *, source_id: str,
                    allow_title_mismatch: bool = False) -> dict[str, int]:
        """Batch write. A contradictory row is **counted and skipped**, not fatal.

        `upsert` raises, because a caller writing one event can act on the error. A batch writer runs unattended
        from a timer: raising there would stop a whole scan over one bad row, and the next run would stop at the
        same row - a source that looks dead for a reason nobody sees. So the batch counts refusals in the return
        value (`refused`) and keeps going; the count is what makes it visible.
        """
        counts = {"inserted": 0, "updated": 0, "refused": 0}
        for event in events:
            try:
                counts[self.upsert(event, source_id=source_id,
                                   allow_title_mismatch=allow_title_mismatch)] += 1
            except EventTitleSubjectMismatch:
                counts["refused"] += 1
        return counts

    # ------------------------------------------------------------------ reading
    def counts_by_source(self) -> dict[str, int]:
        return {str(row[0]): int(row[1]) for row in self.connection.execute(
            "SELECT source_id, COUNT(*) FROM intel_event GROUP BY 1 ORDER BY 2 DESC")}

    def counts_by_type(self) -> dict[str, int]:
        return {str(row[0]): int(row[1]) for row in self.connection.execute(
            "SELECT event_type, COUNT(*) FROM intel_event GROUP BY 1 ORDER BY 2 DESC")}

    def recent(self, limit: int = 20) -> list[dict]:
        rows = self.connection.execute(
            "SELECT event_id, event_type, status, title, event_date, source_published_at, first_detected_at,"
            " confidence, importance, source_id FROM intel_event"
            " ORDER BY COALESCE(event_date, first_detected_at) DESC LIMIT ?", (int(limit),))
        return [dict(row) for row in rows]

    def latency_hours(self, *, phase: str | None = None) -> list[float]:
        """从公开披露到我们发现的间隔（小时）。这是目标函数本身，不是装饰。

        `phase="live"` 才是"雷达有多快"；`backfill` 是"我们回头补课用了多久"，两者混在一起算中位数等于自我欺骗（指令 §10）。

        Round 126：相位**由两个时间戳导出**，不再读 `discovery_phase` 列。原来的写法把"发布至今多久"当相位，于是当初 42.8 小时
        发现的实时事件，过两天再查就变成 `backfill`——我们最关心的那个数会随时间自己消失。判据改为
        `first_detected_at - source_published_at <= LIVE_WINDOW_HOURS`，永远可复算，与查询时刻无关。
        """
        out: list[float] = []
        sql = "SELECT source_published_at, first_detected_at FROM intel_event WHERE source_published_at IS NOT NULL AND first_detected_at IS NOT NULL"
        params: tuple = ()
        for row in self.connection.execute(sql, params):
            try:
                published = datetime.fromisoformat(str(row[0]).replace("Z", "+00:00"))
                detected = datetime.fromisoformat(str(row[1]).replace("Z", "+00:00"))
            except ValueError:
                continue
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
            if detected.tzinfo is None:
                detected = detected.replace(tzinfo=timezone.utc)
            hours = (detected - published).total_seconds() / 3600.0
            if hours < 0:
                continue
            if phase and phase_of_hours(hours) != phase:
                continue
            out.append(hours)
        return sorted(out)

    def recompute_phases(self) -> int:
        """把 `discovery_phase` 列按时间戳重算一遍。列仍给页面读，但**判据只有一处**（`phase_of_hours`）。"""
        rows = self.connection.execute(
            "SELECT event_id, source_published_at, first_detected_at FROM intel_event").fetchall()
        changed = 0
        for event_id, published_raw, detected_raw in rows:
            published, detected = _moment(published_raw), _moment(detected_raw)
            if published is None or detected is None:
                phase = "backfill"
            else:
                phase = phase_of_hours((detected - published).total_seconds() / 3600.0)
            self.connection.execute(
                "UPDATE intel_event SET discovery_phase = ? WHERE event_id = ? AND discovery_phase != ?",
                (phase, event_id, phase))
            changed += 1
        self.connection.commit()
        return changed

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "EventStore":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def _merge_json_list(left: str, right: Sequence[dict], *, key: str) -> str:
    """合并两个 JSON 数组，按 `key` 去重，保持先出现的顺序（证据不重复计数）。"""
    try:
        base = json.loads(left or "[]")
    except ValueError:
        base = []
    seen = {str(item.get(key) or "") for item in base if isinstance(item, dict)}
    for item in right:
        marker = str(item.get(key) or "")
        if marker and marker in seen:
            continue
        base.append(item)
        seen.add(marker)
    return json.dumps(base, ensure_ascii=False)
