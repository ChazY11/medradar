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

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

from .integrity import EventTitleSubjectMismatch, require_title_names_subject
from .schema import Event, canonical_event_id

#: 超过这个窗口才发现，就不是"实时发现"，而是回头补课。
from .window import LIVE_WINDOW_HOURS, phase_for_event, phase_of_hours  # noqa: F401 - 判据唯一来源在 window.py




def _content_signature(**fields: object) -> str:
    """A stable digest of the fields a reader sees, used to tell "we looked again" from "it changed".

    Deliberately excludes `first_detected_at`, `last_verified_at` and `updated_at`: those are our own bookkeeping,
    and including them would make every write look like a change - the defect this prevents.
    """
    blob = json.dumps({key: fields[key] for key in sorted(fields)}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]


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
    content_signature    TEXT,
    canonical_event_id   TEXT,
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
        # Round 752 (R45). CREATE TABLE IF NOT EXISTS never adds a column to a table that already exists, and the
        # live ledger is five weeks old. Without this the first write after the deploy fails on a missing column -
        # measured 2026-12-11: production intel_event had no content_signature. Adding it is idempotent.
        columns = {row[1] for row in self.connection.execute("PRAGMA table_info(intel_event)")}
        if "content_signature" not in columns:
            self.connection.execute("ALTER TABLE intel_event ADD COLUMN content_signature TEXT")
            self.connection.commit()
        if "canonical_event_id" not in columns:
            self.connection.execute("ALTER TABLE intel_event ADD COLUMN canonical_event_id TEXT")
            self.connection.commit()
        self.connection.execute("CREATE INDEX IF NOT EXISTS intel_event_by_canonical ON intel_event(canonical_event_id)")
        self.connection.commit()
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
        incoming_entities = json.dumps(payload["entities"], ensure_ascii=False)
        canonical = canonical_event_id(payload.get("extra") or {})
        select_existing = (
            "SELECT event_id, first_detected_at, entities_json, evidence_json, confidence, importance, "
            "content_signature, canonical_event_id, extra_json FROM intel_event WHERE "
        )
        existing = self.connection.execute(
            select_existing + "event_id = ?", (payload["event_id"],)
        ).fetchone()
        if existing is None and canonical:
            existing = self.connection.execute(
                select_existing + "canonical_event_id = ?", (canonical,)
            ).fetchone()
        if existing is None and canonical:
            # Deployments predating the canonical key have rows whose stored
            # canonical_event_id is NULL/empty. Their old event_id may no longer
            # match the current schema. Learn the official key from same-source
            # legacy candidates so the next scan heals in place instead of adding
            # another duplicate. Earliest row wins if several legacy copies exist.
            legacy_rows = self.connection.execute(
                select_existing + "source_id = ? AND (canonical_event_id IS NULL OR canonical_event_id = '') "
                "ORDER BY first_detected_at, event_id",
                (source_id,),
            ).fetchall()
            for legacy in legacy_rows:
                try:
                    legacy_extra = json.loads(legacy["extra_json"] or "{}")
                except (TypeError, ValueError):
                    legacy_extra = {}
                if canonical_event_id(legacy_extra) == canonical:
                    existing = legacy
                    break
        if existing is not None:
            payload["event_id"] = existing["event_id"]
        now = _now()
        if existing is None:
            self.connection.execute(
                "INSERT INTO intel_event (event_id, event_type, status, title, summary, event_date, event_date_precision,"
                " source_published_at, first_detected_at, last_verified_at, discovery_phase, confidence, importance, source_id,"
                " entities_json, evidence_json, technology_tags_json, regions_json, related_events_json, extra_json, updated_at, content_signature, canonical_event_id)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    payload["event_id"], payload["event_type"], payload["status"], payload["title"], payload["summary"],
                    payload["event_date"], payload["event_date_precision"], payload["source_published_at"],
                    payload["first_detected_at"],
                    # Round 753 (EVOLUTION-002 R46). A **newly discovered** event has, by definition, just been
                    # verified - and yet the adapter may leave `last_verified_at` empty, which wrote NULL.
                    # Measured 2026-12-11: 442 events written in the previous three days had NULL, i.e. the
                    # freshest records were invisible to any "verified recently" measure, which is exactly
                    # backwards. Insert-time verification is the discovery moment; fall back to `now`.
                    payload["last_verified_at"] or now,
                    payload["discovery_phase"],
                    payload["confidence"], payload["importance"], source_id,
                    json.dumps(payload["entities"], ensure_ascii=False),
                    json.dumps(payload["evidence"], ensure_ascii=False),
                    json.dumps(payload["technology_tags"], ensure_ascii=False),
                    json.dumps(payload["regions"], ensure_ascii=False),
                    json.dumps(payload["related_events"], ensure_ascii=False),
                    json.dumps(payload["extra"], ensure_ascii=False), now,
                    _content_signature(
                        status=payload["status"], title=payload["title"], summary=payload["summary"],
                        event_date=payload["event_date"],
                        source_published_at=payload["source_published_at"],
                        discovery_phase=payload["discovery_phase"],
                        evidence=json.dumps(payload["evidence"], ensure_ascii=False),
                        related=json.dumps(payload["related_events"], ensure_ascii=False),
                        extra=json.dumps(payload["extra"], ensure_ascii=False),
                        confidence=float(payload["confidence"] or 0),
                        importance=float(payload["importance"] or 0)),
                    canonical,
                ),
            )
            self.connection.commit()
            return "inserted"

        # 同一笔事件的第二次发现：证据并集，置信度取高，**首见时间不后移**。
        merged_evidence = _merge_json_list(
            existing["evidence_json"], payload["evidence"], key="url", replace_fields=("published_at",)
        )

        # Round 752 (EVOLUTION-002 R45). **`updated_at` must mean "the content changed", not "we looked again".**
        #
        # Measured 2026-12-11: every `openfda_recall` event had `updated_at` rewritten on every two-hour scan (36 of
        # 118 inside three hours, 14-21 per run) with no content change. Two costs: any "what changed?" analysis on
        # this column was reading a scan log, and the immutability claim recorded in R39 for these sources could
        # never be falsified because the marker moved on its own.
        #
        # So: unchanged content -> bump `last_verified_at` only ("we looked, it is the same"). Changed content ->
        # write everything and move `updated_at`. The signature covers exactly what a reader sees.
        signature_now = _content_signature(
            status=payload["status"], title=payload["title"], summary=payload["summary"],
            event_date=payload["event_date"], source_published_at=payload["source_published_at"],
            discovery_phase=payload["discovery_phase"], evidence=merged_evidence,
            related=json.dumps(payload["related_events"], ensure_ascii=False),
            extra=json.dumps(payload["extra"], ensure_ascii=False),
            confidence=max(float(existing["confidence"] or 0), float(payload["confidence"] or 0)),
            importance=max(float(existing["importance"] or 0), float(payload["importance"] or 0)))
        if signature_now == existing["content_signature"]:
            try:
                stored_entities = json.loads(existing["entities_json"] or "[]")
            except (TypeError, ValueError):
                stored_entities = None
            # The content signature predates entity syncing.  If only the entity
            # payload changed (e.g. an identifier/raw spelling was corrected for
            # the same normalized party), this is still a real content update.
            # Never report "verified" while retaining the old subject metadata.
            if stored_entities != json.loads(incoming_entities):
                corrected_canonical = canonical or str(existing["canonical_event_id"] or "")
                self.connection.execute(
                    "UPDATE intel_event SET entities_json=?, canonical_event_id=?, last_verified_at=?, updated_at=?"
                    " WHERE event_id=?",
                    (incoming_entities, corrected_canonical, now, now, payload["event_id"]),
                )
                self.connection.commit()
                return "updated"
            if canonical and not str(existing["canonical_event_id"] or "").strip():
                self.connection.execute(
                    "UPDATE intel_event SET last_verified_at=?, canonical_event_id=? WHERE event_id=?",
                    (now, canonical, payload["event_id"]),
                )
            else:
                self.connection.execute(
                    "UPDATE intel_event SET last_verified_at=? WHERE event_id=?", (now, payload["event_id"]))
            self.connection.commit()
            return "verified"
        self.connection.execute(
            # Round 160: `source_published_at` 必须能被修正。它原来不在 SET 里，于是第一次写进去的发布时刻永久生效——
            # 实测后果：采购车道把采集时刻当发布时刻写入，181 条事件的延迟全部恰好 12 小时；修好解析后重跑仍是旧值。
            # 规则：本次读到的就是本事实；读不到（NULL）说明源没有给出，旧值不该活得比它久。
            # 第 347 轮（Dot #926）。event_date 原来也是 `COALESCE(event_date, ?)`——**第一次写错的
            # 日期永远改不掉**。实测 TREO 召回（Z-0611-2027）被写成 2026-12-04（FDA 发布日），
            # 修好构造逻辑后重跑仍留旧值。与 round 160 对 source_published_at 的规则一致：
            # 本次读到的就是本事实，直接覆盖。
            "UPDATE intel_event SET status=?, title=?, summary=?, entities_json=?, event_date=?,"
            " source_published_at=CASE WHEN ? IS NULL THEN NULL ELSE ? END,"
            " discovery_phase=?, last_verified_at=?, confidence=?, importance=?, evidence_json=?, related_events_json=?,"
            " extra_json=?, updated_at=?, content_signature=?, canonical_event_id=? WHERE event_id=?",
            (
                payload["status"], payload["title"], payload["summary"], incoming_entities, payload["event_date"],
                payload["source_published_at"], payload["source_published_at"],
                payload["discovery_phase"], now,
                max(float(existing["confidence"] or 0), float(payload["confidence"] or 0)),
                max(float(existing["importance"] or 0), float(payload["importance"] or 0)),
                merged_evidence,
                json.dumps(payload["related_events"], ensure_ascii=False),
                json.dumps(payload["extra"], ensure_ascii=False), now, signature_now,
                canonical or str(existing["canonical_event_id"] or ""), payload["event_id"],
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
        counts = {"inserted": 0, "updated": 0, "verified": 0, "refused": 0}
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
        sql = ("SELECT source_id, source_published_at, first_detected_at FROM intel_event"
               " WHERE source_published_at IS NOT NULL AND first_detected_at IS NOT NULL")
        params: tuple = ()
        for source_id, published_raw, detected_raw in self.connection.execute(sql, params):
            try:
                published = datetime.fromisoformat(str(published_raw).replace("Z", "+00:00"))
                detected = datetime.fromisoformat(str(detected_raw).replace("Z", "+00:00"))
            except ValueError:
                continue
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
            if detected.tzinfo is None:
                detected = detected.replace(tzinfo=timezone.utc)
            hours = (detected - published).total_seconds() / 3600.0
            if hours < 0:
                continue
            if phase and phase_for_event(source_id, hours) != phase:
                continue
            out.append(hours)
        return sorted(out)

    def recompute_phases(self) -> int:
        """把 `discovery_phase` 列按时间戳重算一遍。列仍给页面读，但**判据只有一处**（`phase_of_hours`）。"""
        rows = self.connection.execute(
            "SELECT event_id, source_id, source_published_at, first_detected_at FROM intel_event").fetchall()
        changed = 0
        for event_id, source_id, published_raw, detected_raw in rows:
            published, detected = _moment(published_raw), _moment(detected_raw)
            if published is None or detected is None:
                phase = "backfill"
            else:
                phase = phase_for_event(source_id, (detected - published).total_seconds() / 3600.0)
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


def _merge_json_list(left: str, right: Sequence[dict], *, key: str,
                     replace_fields: Sequence[str] = ()) -> str:
    """合并两个 JSON 数组，按 `key` 去重，保持先出现的顺序（证据不重复计数）。"""
    try:
        base = json.loads(left or "[]")
    except ValueError:
        base = []
    index = {str(item.get(key) or ""): i for i, item in enumerate(base) if isinstance(item, dict)}
    authoritative = set(replace_fields)
    for item in right:
        marker = str(item.get(key) or "")
        if marker and marker in index:
            # Same evidence URL seen again: keep the existing record, but fill fields
            # that were previously unknown/empty (e.g. patent evidence published_at
            # was None). Never overwrite an already-recorded non-empty value.
            current = base[index[marker]]
            if isinstance(current, dict) and isinstance(item, dict):
                for field, value in item.items():
                    if field in authoritative:
                        # Publication time is source-record metadata: a corrected adapter may
                        # normalize its shape or clear a previously misused snapshot time.
                        if field not in current or current.get(field) != value:
                            current[field] = value
                        continue
                    if value is None or not str(value).strip():
                        continue
                    existing = current.get(field)
                    if (field not in current or existing is None
                            or (isinstance(existing, str) and not existing.strip())):
                        current[field] = value
            continue
        base.append(item)
        if marker:
            index[marker] = len(base) - 1
    return json.dumps(base, ensure_ascii=False)
