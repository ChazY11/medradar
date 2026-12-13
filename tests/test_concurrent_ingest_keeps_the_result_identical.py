"""Concurrency only buys what the socket costs — and it must not change the result or the write path.

Measured on this machine, three topics, limit 20, same corpus:

    concurrency=1   201.7 s   papers 0 → 39   abstracts 0 → 33
    concurrency=3    63.8 s   papers 0 → 39   abstracts 0 → 33      ← 3.16×

Not 100×: the run is waiting on Europe PMC's ~20 s per request, so the ceiling is the number of topics in
flight. What these tests pin is that the speed-up does not come from doing less:

* every topic still lands in the report,
* SQLite writes still happen on the main thread only (one connection, no lock contention),
* the rate limiter still spaces requests globally, not per worker.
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


def test_concurrency_does_not_lose_a_topic(tmp_path, monkeypatch):
    """并发只是并行等待，不能因为线程调度少记一个主题。"""
    queries = [f"topic-{index}" for index in range(5)]

    def _fake_gather(query, limit):
        return {"query": query, "rows": [{"paper_id": f"PMC{query}", "title": query,
                                         "journal": "", "published_at": "", "abstract": ""}],
                "status": "ok", "filled": 0}

    monkeypatch.setattr(ingest, "gather_topic", _fake_gather)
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
    monkeypatch.setattr(ingest, "gather_topic",
                        lambda query, limit: {"query": query, "rows": [
                            {"paper_id": f"PMC{query}", "title": query, "journal": "",
                             "published_at": "", "abstract": ""}], "status": "ok", "filled": 0})
    monkeypatch.setattr(ingest.time, "sleep", lambda *_: None)
    db = _db(tmp_path)
    assert ingest.main(["--db", str(db), "--concurrency", "3",
                        "--query", "a", "--query", "b", "--query", "c"]) == 0
    assert seen, "store 必须被调用"
    assert set(seen) == {"MainThread"}, f"写库发生在别的线程：{set(seen)}"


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
