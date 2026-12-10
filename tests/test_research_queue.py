"""研究任务队列：租约、幂等、失败上限，以及「没有节点不入队」这条硬约束。"""

from __future__ import annotations

import sqlite3

from medradar.radar import research_queue as queue


def _db(tmp_path):
    return str(tmp_path / "research.db")


def test_enqueue_refuses_without_a_live_node(tmp_path):
    """没有节点心跳时**不许入队**——这是 81,991 条空转队列的教训。"""
    db = _db(tmp_path)
    outcome = queue.enqueue(db, kind="device_research", subject="P160055", label="FARADRIVE+")
    assert outcome.ok is False and outcome.reason.startswith("no_live_node"), outcome.reason
    assert queue.backlog(db)["total"] == 0


def test_force_allows_a_replay_task_and_claim_leases_it(tmp_path):
    db = _db(tmp_path)
    queued = queue.enqueue(db, kind="device_research", subject="P160055", label="FARADRIVE+",
                           mode="replay", force=True, payload={"why": "historical replay"})
    assert queued.ok and queued.reason == "queued", queued.as_dict()

    claimed = queue.claim(db, node_id="newhost", lease_minutes=5)
    assert claimed.ok and claimed.task["state"] == "LEASED", claimed.as_dict()
    assert claimed.task["lease_owner"] == "newhost"
    assert claimed.task["attempts"] == 1
    # 领取本身刷新了心跳，节点因此「活着」
    assert queue.live_nodes(db) == ["newhost"]


def test_dedupe_key_stops_the_same_task_twice(tmp_path):
    db = _db(tmp_path)
    queue.heartbeat(db, "newhost")
    first = queue.enqueue(db, kind="device_research", subject="P160055", mode="live")
    second = queue.enqueue(db, kind="device_research", subject="P160055", mode="live")
    assert first.reason == "queued"
    assert second.ok and second.reason == "already_queued", second.reason
    assert queue.backlog(db)["total"] == 1


def test_report_is_idempotent_and_marks_done(tmp_path):
    db = _db(tmp_path)
    queue.heartbeat(db, "newhost")
    queue.enqueue(db, kind="device_research", subject="P160055", force=True)
    task = queue.claim(db, node_id="newhost").task

    first = queue.report(db, task_id=task["task_id"], node_id="newhost",
                         result={"sections": 4})
    second = queue.report(db, task_id=task["task_id"], node_id="newhost",
                          result={"sections": 4})
    assert first.reason == "done" and first.task["state"] == "DONE"
    assert second.reason.startswith("duplicate"), second.reason
    assert queue.backlog(db)["by_state"]["DONE"] == 1


def test_failure_stops_after_max_attempts(tmp_path):
    """失败要能收敛：到上限就 FAILED，不再无限重试。"""
    db = _db(tmp_path)
    queue.heartbeat(db, "newhost")
    queue.enqueue(db, kind="device_research", subject="P160055", force=True)
    connection = sqlite3.connect(db)
    with connection:
        connection.execute("UPDATE research_task SET max_attempts = 1")
    connection.close()

    task = queue.claim(db, node_id="newhost").task
    outcome = queue.report(db, task_id=task["task_id"], node_id="newhost", ok=False,
                           error="pdf_unreachable")
    assert outcome.task["state"] == "FAILED", outcome.as_dict()
    assert outcome.task["last_error"] == "pdf_unreachable"


def test_an_expired_lease_returns_to_pending(tmp_path):
    """节点崩了不该留下僵尸任务：租约过期即回到可领。"""
    db = _db(tmp_path)
    queue.heartbeat(db, "newhost")
    queue.enqueue(db, kind="device_research", subject="P160055", force=True)
    queue.claim(db, node_id="newhost", lease_minutes=0)
    connection = sqlite3.connect(db)
    with connection:
        connection.execute("UPDATE research_task SET lease_until = '2000-01-01T00:00:00Z'")
    connection.close()
    again = queue.claim(db, node_id="other-node")
    assert again.ok and again.task["lease_owner"] == "other-node", again.as_dict()
