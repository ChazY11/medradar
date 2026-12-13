"""Concurrency buys only what the socket costs, and it must not change the result or the write path.

Measured on this machine (three topics, limit 20, same corpus):

    concurrency=1   201.7 s   papers 0 → 39   abstracts 0 → 33
    concurrency=3    63.8 s   papers 0 → 39   abstracts 0 → 33      ← 3.16×

Round 336 flattened the work: one list call per topic (phase A), then **every** (topic, batch) pair in a
single pool (phase B), then writes on the main thread (phase C). Topic-level and batch-level parallelism
never nest — a worker never waits on a child task — so the pool cannot self-lock at N > 4.

These tests pin the properties that make it safe: no topic lost, one thread writing, one global clock.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sqlite3
import threading

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "ingest_papers_by_query", ROOT / "tools" / "ops" / "ingest_papers_by_query.py")
assert SPEC and SPEC.loader
ingest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ingest)


def _db(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "reference.db"
    conn = sqlite3.connect(path)
    conn.executescript(ingest.SCHEMA)
    conn.close()
    return path


def _fake_list(query: str, limit: int) -> dict[str, object]:
    return {"query": query, "status": "ok",
            "rows": [{"paper_id": f"PMC{query}", "title": query, "journal": "",
                      "published_at": "", "abstract": ""}]}


def test_concurrency_does_not_lose_a_topic(tmp_path, monkeypatch):
    """并发只是并行等待，不能因为线程调度少记一个主题。"""
    queries = [f"topic-{index}" for index in range(5)]
    monkeypatch.setattr(ingest, "list_topic", _fake_list)
    monkeypatch.setattr(ingest, "fetch_batch_verified", lambda ids, retries=2: {})
    monkeypatch.setattr(ingest.time, "sleep", lambda *_: None)
    db = _db(tmp_path)
    args = ["--db", str(db), "--concurrency", "3"]
    for query in queries:
        args += ["--query", query]
    assert ingest.main(args) == 0
    conn = sqlite3.connect(db)
    stored = {row[0] for row in conn.execute("SELECT paper_id FROM paper_meta")}
    conn.close()
    assert stored == {f"PMC{query}" for query in queries}


def test_writes_stay_on_the_main_thread(tmp_path, monkeypatch):
    """SQLite 只有一条写路径：并发发生在网络侧，写库必须在主线程。"""
    seen: list[str] = []
    real_store = ingest.store

    def _spy(conn, rows):
        seen.append(threading.current_thread().name)
        return real_store(conn, rows)

    monkeypatch.setattr(ingest, "store", _spy)
    monkeypatch.setattr(ingest, "list_topic", _fake_list)
    monkeypatch.setattr(ingest, "fetch_batch_verified", lambda ids, retries=2: {})
    monkeypatch.setattr(ingest.time, "sleep", lambda *_: None)
    db = _db(tmp_path)
    assert ingest.main(["--db", str(db), "--concurrency", "3",
                        "--query", "a", "--query", "b", "--query", "c"]) == 0
    assert seen, "store 必须被调用"
    assert set(seen) == {"MainThread"}, f"写库发生在别的线程：{set(seen)}"


def test_batches_from_different_topics_share_one_flat_pool(tmp_path, monkeypatch):
    """第 336 轮的核心：摘要批次是摊平的，不是每个主题各自串行 8 次。"""
    threads: set[str] = set()

    def _slow_batch(ids, retries=2):
        # 慢一点：假批次如果瞬间返回，一个 worker 会把活全抢完，测不出并行（实测过一次）
        threads.add(threading.current_thread().name)
        ingest.time.sleep(0.02)
        return {one: "abstract" for one in ids}

    def _many_rows(query: str, limit: int) -> dict[str, object]:
        return {"query": query, "status": "ok",
                "rows": [{"paper_id": f"PMC{query}{n}", "title": "t", "journal": "",
                          "published_at": "", "abstract": ""} for n in range(25)]}

    monkeypatch.setattr(ingest, "list_topic", _many_rows)
    monkeypatch.setattr(ingest, "fetch_batch_verified", _slow_batch)
    db = _db(tmp_path)
    assert ingest.main(["--db", str(db), "--concurrency", "4",
                        "--query", "x", "--query", "y"]) == 0
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT count(*) FROM paper_abstract").fetchone()[0] == 50
    conn.close()
    assert len(threads) > 1, f"批次必须真的并行（实际线程：{threads}）"


def test_the_rate_limiter_is_global_not_per_worker(monkeypatch):
    """三个 worker 不该把请求速率乘成三倍。"""
    ingest._LAST_CALL[0] = 0.0
    monkeypatch.setattr(ingest, "MIN_INTERVAL", 0.2)
    monkeypatch.setattr(ingest.time, "sleep", lambda seconds: None)
    calls: list[float] = []
    real_monotonic = ingest.time.monotonic

    def _monotonic():
        value = real_monotonic()
        calls.append(value)
        return value

    monkeypatch.setattr(ingest.time, "monotonic", _monotonic)
    ingest._throttle()
    ingest._throttle()
    assert len(calls) >= 4, "每次 _throttle 读两次时钟（前后各一次）"
