"""A negative latency must not be folded into the discovery median as a zero.

Measured on a synthetic ledger, 2026-12-17, `tools/ops/baseline_audit.py`:

    three matched baseline events, latencies 2h, 10h and -6h (a UTC+8 pubDate read as UTC)
    before: 发现延迟: 中位 2.0 小时 · 最短 0.0 · 最长 10.0 · 样本 3
    after:  发现延迟: 中位 6.0 小时 · 最短 2.0 · 最长 10.0 · 样本 2
            **负时延 1 条**（我们先看见、它后被发布）

`max(0.0, hours)` turned one clock bug into the *fastest discovery on record* and pulled the
median down from 6.0h to 2.0h - a fabricated improvement of the single number the programme is
judged on. `discovery_latency.py` already learned this (see `docs/radar/DISCOVERY_LATENCY.md` §3:
"负时延不进 LIVE 中位数，那会把 bug 算成成绩，单独列出"), and both tools now share the rule and
the same aware-datetime arithmetic.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

TOOLS = pathlib.Path(__file__).resolve().parents[1] / "tools" / "ops"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import baseline_audit as ba  # noqa: E402

SCHEMA = """
CREATE TABLE intel_event (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'completed',
    title TEXT NOT NULL,
    event_date TEXT,
    source_published_at TEXT,
    first_detected_at TEXT NOT NULL,
    source_id TEXT NOT NULL DEFAULT '',
    entities_json TEXT NOT NULL DEFAULT '[]'
);
"""

#: (event_id, event_date, published, detected, acquirer, target) - latency 2h, 10h and a -6h clock bug.
EVENTS = [
    ("e1", "2026-01-10", "2026-01-10T00:00:00+00:00", "2026-01-10T02:00:00+00:00",
     "Haemonetics", "Vivasure Medical"),
    ("e2", "2026-01-11", "2026-01-11T00:00:00+00:00", "2026-01-11T10:00:00+00:00",
     "Envista Holdings", "Versah"),
    ("e3", "2026-01-12", "2026-01-12T12:00:00+00:00", "2026-01-12T06:00:00+00:00",
     "Merit Medical Systems", "View Point"),
]

BASELINE = [
    {"company": "Haemonetics", "target": "Vivasure Medical Limited", "event_date": "2026-01-10", "split": "holdout"},
    {"company": "Envista Holdings", "target": "Versah LLC", "event_date": "2026-01-11", "split": "holdout"},
    {"company": "Merit Medical Systems", "target": "View Point", "event_date": "2026-01-12", "split": "holdout"},
]


def _fixture(tmp_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    db = tmp_path / "radar.db"
    conn = sqlite3.connect(db)
    try:
        conn.executescript(SCHEMA)
        for event_id, event_date, published, detected, acquirer, target in EVENTS:
            conn.execute(
                "INSERT INTO intel_event (event_id, event_type, title, event_date, source_published_at,"
                " first_detected_at, source_id, entities_json) VALUES (?,?,?,?,?,?,?,?)",
                (event_id, "acquisition", event_id, event_date, published, detected, "hkex_news",
                 json.dumps([{"name": acquirer, "role": "acquirer"}, {"name": target, "role": "target"}])))
        conn.commit()
    finally:
        conn.close()
    baseline = tmp_path / "events_baseline.jsonl"
    baseline.write_text("".join(json.dumps(row) + "\n" for row in BASELINE), encoding="utf-8")
    return baseline, db


def test_a_clock_bug_is_not_the_fastest_discovery_on_record(tmp_path, capsys):
    baseline, db = _fixture(tmp_path)
    assert ba.main(["--baseline", str(baseline), "--db", str(db)]) == 0
    out = capsys.readouterr().out

    assert "发现率" in out and "3/3" in out.replace(" ", ""), out
    assert "中位 6.0 小时" in out, f"median must be over 2h and 10h only; got:\n{out}"
    assert "样本 2" in out, out
    assert "最短 0.0" not in out, f"the -6h clock bug was folded in as a 0-hour discovery:\n{out}"
    assert "负时延 1 条" in out, out
    assert "Merit Medical Systems" in out, out


def test_only_negative_samples_means_no_median_at_all(tmp_path, capsys):
    """No positive samples left -> say 'no computable sample', not a 0.0h median."""
    baseline, db = _fixture(tmp_path)
    conn = sqlite3.connect(db)
    try:
        conn.execute("UPDATE intel_event SET first_detected_at = '2026-01-09T23:30:00+00:00' WHERE event_id='e1'")
        conn.execute("UPDATE intel_event SET first_detected_at = '2026-01-10T23:30:00+00:00' WHERE event_id='e2'")
        conn.commit()
    finally:
        conn.close()
    assert ba.main(["--baseline", str(baseline), "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "没有可计算的样本" in out, out
    assert "负时延 3 条" in out, out


def test_an_aware_offset_survives_the_arithmetic(capsys=None):
    """`2026-12-08T21:14:00+08:00` is 13:14Z, not 21:14Z - the exact error behind the 4 negatives."""
    hours = ba._hours("2026-12-08T21:14:00+08:00", "2026-12-08T13:19:33+00:00")
    assert hours is not None and abs(hours - 0.0925) < 0.01, hours

    naive = ba._hours("2026-12-08T09:00:00", "2026-12-08T10:00:00")
    assert naive == 1.0, "naive timestamps are read as UTC, same as discovery_latency._hours"

    assert ba._hours(None, "2026-01-01T00:00:00+00:00") is None
    assert ba._hours("not a date", "2026-01-01T00:00:00+00:00") is None


def test_the_tool_takes_its_latency_rule_from_the_same_instrument():
    text = (TOOLS / "baseline_audit.py").read_text(encoding="utf-8")
    assert "max(0.0," not in text, "clamping a negative latency into the median is the bug this file guards"
    assert "from statistics import median" in text
    assert "tzinfo is None" in text, "naive values must be pinned to UTC, not left to the host clock"
