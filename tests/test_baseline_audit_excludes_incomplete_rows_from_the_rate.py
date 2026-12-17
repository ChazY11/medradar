"""基准条目不完整时，它不能进发现率的分母。

实测（2026-12-17，合成台账）：基准 3 条 —— 1 条完整且被命中（Haemonetics → Vivasure Medical），
2 条缺标的名（`target: ""` / `target: null`，`build_baseline.py` 在正文抽不出标的时写的就是这种行）：

    before:  发现率（按来源集合）
                holdout   1/3   =  33.3%
    after:   基准 3 条（可匹配 1 · 不完整 2，不进分母）
             发现率（按来源集合，分母 = 可匹配的基准条目，不含基准不完整的行）
                holdout   1/1   = 100.0%
             基准不完整 2 条（缺收购方名或标的名，匹配不上，**不计入发现率分母**，也不是我们的漏报）

`miss_reason()` 自己写着这些是「基准本身不完整，不算我们的漏报」，但 `main()` 先把它们
`total += 1` / `missing += 1` 放进桶里，再才去找原因——于是一条基准自己没写的行，把**目标函数上唯一的数**
（发现率）压低了 67 个百分点。发现率只应该在「能被匹配的基准条目」上算：完整的一条 1/1 是 100%，
分母里塞进两条根本匹配不上的行，量到的就不是雷达的能力，是基准的缺口。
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

#: 一条命中的事件：披露 2026-01-10T00:00Z，看见 03:00Z（3 小时，live）。
EVENT = ("e1", "2026-01-10", "2026-01-10T00:00:00+00:00", "2026-01-10T03:00:00+00:00",
         "Haemonetics", "Vivasure Medical", "live")

FOUND_ROW = {"company": "Haemonetics", "target": "Vivasure Medical Limited",
             "event_date": "2026-01-10", "split": "holdout"}


def _run(tmp_path: pathlib.Path, rows: list[dict], capsys) -> str:
    db = tmp_path / "radar.db"
    conn = sqlite3.connect(db)
    try:
        conn.executescript(SCHEMA)
        event_id, event_date, published, detected, acquirer, target, phase = EVENT
        conn.execute(
            "INSERT INTO intel_event (event_id, event_type, title, event_date, source_published_at,"
            " first_detected_at, source_id, entities_json, discovery_phase) VALUES (?,?,?,?,?,?,?,?,?)",
            (event_id, "acquisition", event_id, event_date, published, detected, "hkex_news",
             json.dumps([{"name": acquirer, "role": "acquirer"}, {"name": target, "role": "target"}]),
             phase))
        conn.commit()
    finally:
        conn.close()
    baseline = tmp_path / "events_baseline.jsonl"
    baseline.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    assert ba.main(["--baseline", str(baseline), "--db", str(db)]) == 0
    return capsys.readouterr().out


def test_incomplete_rows_are_not_in_the_denominator(tmp_path, capsys):
    """1 条完整且命中 = 1/1 = 100.0%，不是 1/3 = 33.3%。"""
    rows = [
        FOUND_ROW,
        {"company": "ResMed", "target": "", "event_date": "2026-02-01", "split": "holdout"},
        {"company": "Dexcom", "target": None, "event_date": None, "split": "holdout"},
    ]
    out = _run(tmp_path, rows, capsys)

    assert "1/1" in out.replace(" ", ""), out
    assert "100.0%" in out, out
    assert "1/3" not in out.replace(" ", ""), f"an unmatched baseline row shrank the discovery rate:\n{out}"
    assert "33.3%" not in out, out
    assert "可匹配 1" in out and "不完整 2" in out, "the report must say what the denominator is:\n" + out
    # these rows are still named, with the reason, so nothing is hidden - just not counted as our miss
    assert "基准不完整 2 条" in out, out
    assert "不计入发现率分母" in out, out
    assert out.count("基准条目无标的名") == 2, out


def test_an_incomplete_row_is_not_listed_as_a_miss(tmp_path, capsys):
    rows = [
        FOUND_ROW,
        {"company": "ResMed", "target": "", "event_date": "2026-02-01", "split": "holdout"},
    ]
    out = _run(tmp_path, rows, capsys)

    assert "漏报 1 条" not in out and "\n  漏报" not in out, (
        f"an incomplete baseline row is not our miss:\n{out}")
    assert "基准不完整 1 条" in out, out


def test_a_row_without_an_acquirer_name_is_also_incomplete(tmp_path, capsys):
    rows = [
        FOUND_ROW,
        {"company": "", "target": "Some Device Maker", "event_date": "2026-03-01", "split": "holdout"},
    ]
    out = _run(tmp_path, rows, capsys)

    assert "基准条目无收购方名" in out, out
    assert ba._incomplete({"company": "", "target": "Some Device Maker"}) == "基准条目无收购方名"
    assert ba._incomplete({"company": "ResMed", "target": "  "}) == "基准条目无标的名"
    assert ba._incomplete(FOUND_ROW) is None, "a complete row must be counted"


def test_a_split_with_nothing_matchable_says_so_instead_of_zero_percent(tmp_path, capsys):
    """0/0 不是 0.0% —— 没有可匹配的条目就不能报一个发现率。"""
    rows = [
        {"company": "ResMed", "target": "", "event_date": "2026-02-01", "split": "holdout"},
    ]
    out = _run(tmp_path, rows, capsys)

    assert "0/0" not in out, out
    assert "0.0%" not in out, f"0/0 must not be printed as a zero discovery rate:\n{out}"
    assert "没有可匹配的基准条目" in out, out


def test_an_all_incomplete_baseline_reports_no_rate_at_all(tmp_path, capsys):
    rows = [
        {"company": "ResMed", "target": None, "event_date": None, "split": "holdout"},
        {"company": "Dexcom", "target": "", "event_date": None, "split": "dev"},
    ]
    out = _run(tmp_path, rows, capsys)

    assert "发现率无法计算" in out, out
    assert "基准不完整 2 条" in out, out
    assert "=" not in out.split("发现率")[1].split("\n")[1], f"no rate may be printed:\n{out}"
