"""同一条基准命中多条事件时，量时延的那条必须是**最早首见**，不是 SQLite 扫到的第一条。

实测（2026-12-17，合成台账，基准 1 条 Haemonetics → Vivasure Medical，事件库里两条同（收购方, 标的）
的事件：一条 backfill 回填的 1200h，一条 live 当场发现的 3h）：

    backfill 行先插入                          live 行先插入
    --------------------------------------    --------------------------------------
    发现延迟 live: 没有 live 样本              发现延迟 live: 中位 3.0 小时
    backfill: 中位 1200.0 小时

`match()` 直接在循环里 `return` 第一条匹配的事件，于是**目标函数上唯一的那个数取决于插入顺序**。
`intel_event` 的 `SELECT` 没有 `ORDER BY`，行序是 SQLite 的实现细节，不是事实。

规则改成：把匹配的事件全部取出，取 `first_detected_at` 最小的那条——「我们第一次知道这件事」就是发现，
同一条基准后面的重复事件行只是同一件事的第二次记录，不是第二次发现。这个规则**不挑对我们有利的数**：
若最早看见的那条时延 24h、later 那行时延 3h（披露时钟本身更晚），报的是 24h，不是 3h。
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

TOOLS = pathlib.Path(__file__).resolve().parents[1] / "tools" / "ops"
for p in (str(TOOLS), str(pathlib.Path(__file__).resolve().parents[1])):
    if p not in sys.path:
        sys.path.insert(0, p)

import baseline_audit as ba  # noqa: E402

SCHEMA = """
CREATE TABLE intel_event (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    title TEXT NOT NULL,
    event_date TEXT,
    source_published_at TEXT,
    first_detected_at TEXT NOT NULL,
    source_id TEXT NOT NULL DEFAULT '',
    entities_json TEXT NOT NULL DEFAULT '[]',
    discovery_phase TEXT
);
"""

ENTITIES = json.dumps([{"name": "Haemonetics", "role": "acquirer"},
                       {"name": "Vivasure Medical", "role": "target"}])

#: 同一条基准的两条事件行：(event_id, published, detected, phase) —— live 3h 与 backfill 1200h。
BACKFILL_AND_LIVE = [
    ("e_backfill", "2026-01-10T00:00:00+00:00", "2026-03-01T00:00:00+00:00", "backfill"),
    ("e_live", "2026-01-10T00:00:00+00:00", "2026-01-10T03:00:00+00:00", "live"),
]

BASELINE_ROW = {"company": "Haemonetics", "target": "Vivasure Medical Limited",
                "event_date": "2026-01-10", "split": "holdout"}


def _ledger(tmp_path: pathlib.Path, rows: list[tuple[str, str, str, str]], name: str = "radar.db") -> pathlib.Path:
    db = tmp_path / name
    conn = sqlite3.connect(db)
    try:
        conn.executescript(SCHEMA)
        for event_id, published, detected, phase in rows:
            conn.execute(
                "INSERT INTO intel_event (event_id, event_type, title, event_date, source_published_at,"
                " first_detected_at, source_id, entities_json, discovery_phase) VALUES (?,?,?,?,?,?,?,?,?)",
                (event_id, "acquisition", "Haemonetics completes acquisition of Vivasure Medical",
                 "2026-01-10", published, detected, "sec_edgar", ENTITIES, phase))
        conn.commit()
    finally:
        conn.close()
    return db


def _run(tmp_path: pathlib.Path, db: pathlib.Path, capsys) -> str:
    baseline = tmp_path / "events_baseline.jsonl"
    baseline.write_text(json.dumps(BASELINE_ROW) + "\n", encoding="utf-8")
    assert ba.main(["--baseline", str(baseline), "--db", str(db)]) == 0
    return capsys.readouterr().out


def test_the_reported_latency_does_not_depend_on_insertion_order(tmp_path: pathlib.Path, capsys) -> None:
    """两条事件，同一份基准：回填行先插入与 live 行先插入必须报同一个数。"""
    out_backfill_first = _run(tmp_path, _ledger(tmp_path, BACKFILL_AND_LIVE, "a.db"), capsys)
    out_live_first = _run(tmp_path, _ledger(tmp_path, list(reversed(BACKFILL_AND_LIVE)), "b.db"), capsys)

    for out in (out_backfill_first, out_live_first):
        assert "发现延迟 live" in out, f"the live discovery must be the one measured:\n{out}"
        assert "中位 3.0 小时 · 最短 3.0 · 最长 3.0 · 样本 1" in out, out
        assert "1200.0" not in out, f"the later backfill copy was used as the discovery:\n{out}"
        assert "没有 live 样本" not in out, out

    assert out_backfill_first.split("发现延迟")[1] == out_live_first.split("发现延迟")[1], (
        "two ledgers holding the same two events must print the same latency section:\n"
        f"{out_backfill_first}\n---\n{out_live_first}")


def test_the_duplicate_is_reported_rather_than_hidden(tmp_path: pathlib.Path, capsys) -> None:
    """一条基准对上多条事件时，报告里要写明选了哪一条——读者要能复核。"""
    out = _run(tmp_path, _ledger(tmp_path, BACKFILL_AND_LIVE), capsys)
    assert "1 条基准在事件库里有多个匹配事件" in out, out
    assert "e_live" in out and "2026-01-10T03:00:00" in out, out
    assert "最早首见" in out, out


def test_matches_returns_earliest_first_and_match_takes_it() -> None:
    events = [
        {"event_id": "e_late", "event_date": "2026-01-10", "acquirer": "Haemonetics",
         "target": "Vivasure Medical", "first_detected_at": "2026-03-01T00:00:00+00:00"},
        {"event_id": "e_early", "event_date": "2026-01-10", "acquirer": "Haemonetics",
         "target": "Vivasure Medical", "first_detected_at": "2026-01-10T03:00:00+00:00"},
    ]
    found = ba.matches(BASELINE_ROW, events)
    assert [e["event_id"] for e in found] == ["e_early", "e_late"], found
    assert ba.match(BASELINE_ROW, events)["event_id"] == "e_early"

    # 同一时刻（或完全同形的输入）按 event_id 收尾，两次调用必须给同一条。
    twins = [dict(events[1], event_id="e_b"), dict(events[1], event_id="e_a")]
    assert ba.match(BASELINE_ROW, twins)["event_id"] == "e_a"
    assert ba.match(BASELINE_ROW, list(reversed(twins)))["event_id"] == "e_a"


def test_the_earliest_detection_wins_even_when_a_later_row_shows_a_faster_number() -> None:
    """规则是「最早看见」，不是「最漂亮的时延」。"""
    events = [
        # 我们先看到的那条：24 小时。
        {"event_id": "e_first", "event_date": "2026-01-10", "acquirer": "Haemonetics",
         "target": "Vivasure Medical", "source_published_at": "2026-01-10T00:00:00+00:00",
         "first_detected_at": "2026-01-11T00:00:00+00:00", "discovery_phase": "live"},
        # 后一条记录：披露晚一天，时延只有 3 小时——但它不是我们第一次知道。
        {"event_id": "e_second", "event_date": "2026-01-11", "acquirer": "Haemonetics",
         "target": "Vivasure Medical", "source_published_at": "2026-01-11T23:00:00+00:00",
         "first_detected_at": "2026-01-12T02:00:00+00:00", "discovery_phase": "live"},
    ]
    hit = ba.match(BASELINE_ROW, events)
    assert hit["event_id"] == "e_first", hit
    assert abs(ba._hours(hit["source_published_at"], hit["first_detected_at"]) - 24.0) < 0.01


def test_naive_and_aware_detection_stamps_sort_by_the_real_instant() -> None:
    """naive 的旧行按 UTC（与 `_hours` 同一条规则），不能因为比较不了就被丢掉或抛 TypeError。"""
    events = [
        # naive，按 UTC 是 2026-01-10T03:00Z —— 最早。
        {"event_id": "e_naive", "event_date": "2026-01-10", "acquirer": "Haemonetics",
         "target": "Vivasure Medical", "first_detected_at": "2026-01-10T03:00:00"},
        # aware，+08:00 的 2026-01-10T09:00 是 01:00Z —— 比上面那条早。
        {"event_id": "e_aware", "event_date": "2026-01-10", "acquirer": "Haemonetics",
         "target": "Vivasure Medical", "first_detected_at": "2026-01-10T09:00:00+08:00"},
    ]
    assert [e["event_id"] for e in ba.matches(BASELINE_ROW, events)] == ["e_aware", "e_naive"]
    # 一个解析不了的首见时间排在最后，而不是让整次审计崩掉。
    broken = [{"event_id": "e_broken", "event_date": "2026-01-10", "acquirer": "Haemonetics",
               "target": "Vivasure Medical", "first_detected_at": "not a date"}, events[0]]
    assert [e["event_id"] for e in ba.matches(BASELINE_ROW, broken)] == ["e_naive", "e_broken"]


def test_the_first_match_in_the_loop_is_gone() -> None:
    text = (TOOLS / "baseline_audit.py").read_text(encoding="utf-8")
    assert "return sorted(found, key=_detected_key)" in text, "the choice must be ordered, not scan-order"
    assert "        return event\n    return None" not in text, (
        "match() still returns the first row the scan produced - insertion order would decide the latency"
    )
    assert "最早首见" in text, "the rule must be written down next to the code that applies it"
