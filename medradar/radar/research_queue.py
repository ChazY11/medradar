"""研究任务队列：让算力节点**领取**任务而不是被动收推送。

为什么单独一张表而不是复用 `processing_queue`
--------------------------------------------
`processing_queue` 的行键是 `observation_id`（观测级、由引擎内部产生），
而研究任务的主体是**产品/提交号**、由调度侧发起、要在另一台机器上执行并回传证据。
两者生命周期不同，硬塞进一张表会让「谁在等谁」再次说不清——正是 255 轮那个坑。

但**教训是共用的**：没有消费者时，任务不得无限堆积。

四条硬约束（每条都有来由）
--------------------------
1. **没有活跃节点就不入队**：`enqueue()` 要求 15 分钟内有节点心跳，否则返回
   `refused` 与原因。历史事故：`AI_PENDING 81,991 / AI_DONE 0` 就是「只入队、没人取」。
2. **租约而非锁**：`claim()` 写 `lease_until`。节点崩了租约自然过期，任务回到可领状态，
   不需要人工解锁，也不会出现「已领取但永远不回来」的僵尸任务。
3. **幂等**：`dedupe_key` 唯一；`report()` 对同一任务重复提交只落一次（第二次返回 `duplicate`）。
4. **失败有上限**：`attempts >= max_attempts` 时状态转 `FAILED` 并保留 `last_error`，
   不再自动重试——避免「永远重试、永远不报错」的黑洞。

状态机：`PENDING → LEASED → DONE | FAILED`，任一端可 `CANCELLED`。
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS research_task (
    task_id      TEXT PRIMARY KEY,
    dedupe_key   TEXT NOT NULL UNIQUE,
    kind         TEXT NOT NULL,
    subject      TEXT NOT NULL,
    label        TEXT,
    mode         TEXT NOT NULL DEFAULT 'live',
    priority     INTEGER NOT NULL DEFAULT 100,
    state        TEXT NOT NULL DEFAULT 'PENDING',
    attempts     INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    lease_owner  TEXT,
    lease_until  TEXT,
    payload      TEXT,
    result       TEXT,
    last_error   TEXT,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS research_task_state ON research_task(state, priority);
CREATE TABLE IF NOT EXISTS research_node (
    node_id      TEXT PRIMARY KEY,
    last_seen_at TEXT NOT NULL,
    note         TEXT
);
"""

NODE_TTL_MINUTES = 15


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(moment: datetime | None = None) -> str:
    return (moment or _now()).isoformat().replace("+00:00", "Z")


def connect(db: str) -> sqlite3.Connection:
    connection = sqlite3.connect(db, timeout=30)  # a writer may hold the lock: wait, do not fail the task
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA)
    return connection


@dataclass
class Outcome:
    ok: bool
    reason: str = ""
    task: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "reason": self.reason, "task": self.task}


def heartbeat(db: str, node_id: str, *, note: str = "") -> None:
    connection = connect(db)
    try:
        with connection:
            connection.execute(
                "INSERT INTO research_node(node_id, last_seen_at, note) VALUES(?,?,?)"
                " ON CONFLICT(node_id) DO UPDATE SET last_seen_at=excluded.last_seen_at,"
                " note=excluded.note", (node_id, _iso(), note))
    finally:
        connection.close()


def live_nodes(db: str) -> list[str]:
    cutoff = _iso(_now() - timedelta(minutes=NODE_TTL_MINUTES))
    connection = connect(db)
    try:
        return [row["node_id"] for row in connection.execute(
            "SELECT node_id FROM research_node WHERE last_seen_at >= ? ORDER BY node_id", (cutoff,))]
    finally:
        connection.close()


def task_subjects(db: str) -> set[str]:
    """Subjects that already have a research task (any state).

    The enqueue CLI subtracts these before applying its limit so ``--limit 400`` keeps
    meaning 400 *new* candidates. Production 2026-12-17: the same top 400 candidates were
    returned every run, dedupe rejected all 400, and 68 of 534 addressable subjects in the
    90-day window never reached the queue.
    """
    connection = connect(db)
    try:
        return {str(row[0]) for row in connection.execute("SELECT DISTINCT subject FROM research_task")}
    finally:
        connection.close()


def enqueue(db: str, *, kind: str, subject: str, label: str = "", mode: str = "live",
            priority: int = 100, payload: dict[str, Any] | None = None,
            dedupe_key: str | None = None, force: bool = False) -> Outcome:
    """入队。**没有活跃节点时拒绝**，除非 `force=True`（人工补录历史回放等）。"""
    nodes = live_nodes(db)
    if not nodes and not force:
        return Outcome(False, "no_live_node: 没有任何研究节点在 15 分钟内报过心跳；"
                              "按规则不入队，避免重演 81,991 条空转队列")
    key = dedupe_key or f"{kind}|{subject}|{mode}"
    now = _iso()
    task_id = f"{kind}:{subject}:{mode}"
    connection = connect(db)
    try:
        with connection:
            existing = connection.execute(
                "SELECT * FROM research_task WHERE dedupe_key = ?", (key,)).fetchone()
            if existing:
                return Outcome(True, "already_queued", dict(existing))
            connection.execute(
                "INSERT INTO research_task(task_id, dedupe_key, kind, subject, label, mode,"
                " priority, state, payload, created_at, updated_at)"
                " VALUES(?,?,?,?,?,?,?, 'PENDING', ?,?,?)",
                (task_id, key, kind, subject, label or None, mode, int(priority),
                 json.dumps(payload or {}, ensure_ascii=False), now, now))
            row = connection.execute(
                "SELECT * FROM research_task WHERE task_id = ?", (task_id,)).fetchone()
            return Outcome(True, "queued", dict(row))
    finally:
        connection.close()


def claim(db: str, *, node_id: str, lease_minutes: int = 30) -> Outcome:
    """领一条任务。领取本身刷新节点心跳——能用就说明活着。"""
    heartbeat(db, node_id)
    connection = connect(db)
    try:
        with connection:
            connection.execute(
                "UPDATE research_task SET state='PENDING', lease_owner=NULL, lease_until=NULL,"
                " updated_at=? WHERE state='LEASED' AND lease_until < ?", (_iso(), _iso()))
            row = connection.execute(
                "SELECT * FROM research_task WHERE state='PENDING'"
                " ORDER BY priority ASC, created_at ASC LIMIT 1").fetchone()
            if row is None:
                return Outcome(False, "empty: 没有待领取的任务")
            if int(row["attempts"]) >= int(row["max_attempts"]):
                connection.execute(
                    "UPDATE research_task SET state='FAILED', updated_at=?"
                    " WHERE task_id = ?", (_iso(), row["task_id"]))
                return Outcome(False, f"exhausted: 任务 {row['task_id']} 已达最大尝试次数")
            connection.execute(
                "UPDATE research_task SET state='LEASED', lease_owner=?, lease_until=?,"
                " attempts=attempts+1, updated_at=? WHERE task_id = ?",
                (node_id, _iso(_now() + timedelta(minutes=lease_minutes)), _iso(),
                 row["task_id"]))
            fresh = connection.execute(
                "SELECT * FROM research_task WHERE task_id = ?", (row["task_id"],)).fetchone()
            return Outcome(True, "leased", dict(fresh))
    finally:
        connection.close()


def report(db: str, *, task_id: str, node_id: str, result: dict[str, Any] | None = None,
           ok: bool = True, error: str = "") -> Outcome:
    """回传结果。幂等：已 DONE 的任务再报返回 duplicate。"""
    connection = connect(db)
    try:
        with connection:
            row = connection.execute(
                "SELECT * FROM research_task WHERE task_id = ?", (task_id,)).fetchone()
            if row is None:
                return Outcome(False, "unknown_task")
            if row["state"] in ("DONE", "CANCELLED"):
                return Outcome(True, f"duplicate: 任务已是 {row['state']}", dict(row))
            state = "DONE" if ok else ("FAILED" if int(row["attempts"]) >= int(row["max_attempts"])
                                       else "PENDING")
            connection.execute(
                "UPDATE research_task SET state=?, result=?, last_error=?, lease_owner=NULL,"
                " lease_until=NULL, updated_at=? WHERE task_id = ?",
                (state, json.dumps(result or {}, ensure_ascii=False) if ok else row["result"],
                 None if ok else (error or "reported_failure"), _iso(), task_id))
            fresh = connection.execute(
                "SELECT * FROM research_task WHERE task_id = ?", (task_id,)).fetchone()
            return Outcome(True, state.lower(), dict(fresh))
    finally:
        connection.close()


def cancel(db: str, task_id: str, reason: str = "") -> Outcome:
    connection = connect(db)
    try:
        with connection:
            connection.execute(
                "UPDATE research_task SET state='CANCELLED', last_error=?, updated_at=?"
                " WHERE task_id = ? AND state <> 'DONE'", (reason or "cancelled_by_operator",
                                                           _iso(), task_id))
            row = connection.execute(
                "SELECT * FROM research_task WHERE task_id = ?", (task_id,)).fetchone()
            return Outcome(row is not None, "cancelled", dict(row) if row else None)
    finally:
        connection.close()


def backlog(db: str) -> dict[str, Any]:
    connection = connect(db)
    try:
        rows = connection.execute(
            "SELECT state, COUNT(*) AS n FROM research_task GROUP BY state").fetchall()
        by_state = {row["state"]: int(row["n"]) for row in rows}
        return {"by_state": by_state, "total": sum(by_state.values()),
                "pending": by_state.get("PENDING", 0), "leased": by_state.get("LEASED", 0),
                "live_nodes": live_nodes(db)}
    finally:
        connection.close()
