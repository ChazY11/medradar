"""`baseline_audit` must not fold backfilled events into the discovery-latency median.

The programme is judged on *how fast we see a disclosure when it happens* — that is the `live`
phase only. `backfill` is us catching up on history afterwards; its number measures the source's
own lag, not the radar's speed. Measured on the production ledger 2026-12-17 (`discovery_latency.py`
output quoted across that day's rounds): `相位: backfill 1,919 · live 37` — mixing the two into one
median makes the radar's speed look like the backfill lag.

Measured on a synthetic ledger, 2026-12-17, `tools/ops/baseline_audit.py`:

    e1 live 3h · e2 live 5h · e3 backfill 500h   (three matched baseline events)

    with `discovery_phase`:
      发现延迟 live（披露到首见，雷达自己的速度）: 中位 4.0 小时 · 最短 3.0 · 最长 5.0 · 样本 2
      backfill（事后回填，量的是补课窗口，不是速度）: 中位 500.0 小时 · 最短 500.0 · 最长 500.0 · 样本 1

    without the column (an older/minimal ledger):
      发现延迟（库内无 discovery_phase 列，未分相位）: 中位 5.0 小时 · 最短 3.0 · 最长 500.0 · 样本 3

`5.0` is the mixed median. When the column exists it must never be printed as a discovery latency;
when it does not exist the tool must say it could not split, rather than pretend the mixed number
is the live one. If every hit is `backfill`, the tool prints `没有 live 样本` instead of a live
median (and the backfill line then honestly covers all three samples).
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
    entities_json TEXT NOT NULL DEFAULT '[]',
    discovery_phase TEXT
);
"""

#: (event_id, event_date, published, detected, acquirer, target, phase) - latency 3h, 5h and 500h.
EVENTS = [
    ("e1", "2026-01-10", "2026-01-10T00:00:00+00:00", "2026-01-10T03:00:00+00:00",
     "Haemonetics", "Vivasure Medical", "live"),
    ("e2", "2026-01-11", "2026-01-11T00:00:00+00:00", "2026-01-11T05:00:00+00:00",
     "Envista Holdings", "Versah", "live"),
    ("e3", "2026-01-12", "2026-01-12T00:00:00+00:00", "2026-02-01T20:00:00+00:00",
     "Merit Medical Systems", "View Point", "backfill"),
]

BASELINE = [
    {"company": "Haemonetics", "target": "Vivasure Medical Limited", "event_date": "2026-01-10", "split": "holdout"},
    {"company": "Envista Holdings", "target": "Versah LLC", "event_date": "2026-01-11", "split": "holdout"},
    {"company": "Merit Medical Systems", "target": "View Point", "event_date": "2026-01-12", "split": "holdout"},
]


def _fixture(tmp_path: pathlib.Path, phases: list[str | None]) -> tuple[pathlib.Path, pathlib.Path]:
    db = tmp_path / "radar.db"
    conn = sqlite3.connect(db)
    try:
        conn.executescript(SCHEMA)
        for row, phase in zip(EVENTS, phases):
            event_id, event_date, published, detected, acquirer, target, _ = row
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
    baseline.write_text("".join(json.dumps(row) + "\n" for row in BASELINE), encoding="utf-8")
    return baseline, db


def _run(baseline: pathlib.Path, db: pathlib.Path, capsys) -> str:
    assert ba.main(["--baseline", str(baseline), "--db", str(db)]) == 0
    return capsys.readouterr().out


def test_live_and_backfill_are_never_mixed_into_one_median(tmp_path, capsys):
    baseline, db = _fixture(tmp_path, ["live", "live", "backfill"])
    out = _run(baseline, db, capsys)

    assert "发现延迟 live" in out, out
    assert "中位 4.0 小时 · 最短 3.0 · 最长 5.0 · 样本 2" in out, f"live must be 3h+5h only:\n{out}"
    assert "backfill" in out and "中位 500.0 小时" in out, out
    # The mixed median over all three samples would be 5.0h - that is the bug this file guards.
    assert "中位 5.0 小时" not in out, f"the 500h backfill sample leaked into a median:\n{out}"
    assert "样本 3" not in out, f"live and backfill were pooled into one bucket:\n{out}"


def test_no_live_sample_is_said_out_loud(tmp_path, capsys):
    """All hits backfilled -> do not report the backfill lag as the radar's speed."""
    baseline, db = _fixture(tmp_path, ["backfill", "backfill", "backfill"])
    out = _run(baseline, db, capsys)

    assert "没有 live 样本" in out, out
    # no live number may be printed at all - only the explicit "there is none" note
    assert [line for line in out.splitlines() if "发现延迟 live" in line] == [
        "  发现延迟 live: 没有 live 样本——命中的事件全是 backfill 或相位未知"], out
    assert "backfill" in out and "样本 3" in out, out


def test_a_ledger_without_the_phase_column_says_it_could_not_split(tmp_path, capsys):
    """An older/minimal ledger has no `discovery_phase`: report one number and label it as unsplit."""
    baseline, db = _fixture(tmp_path, ["live", "live", "backfill"])
    conn = sqlite3.connect(db)
    try:
        conn.execute("ALTER TABLE intel_event DROP COLUMN discovery_phase")
        conn.commit()
    finally:
        conn.close()
    out = _run(baseline, db, capsys)

    assert "未分相位" in out, out
    assert "中位 5.0 小时 · 最短 3.0 · 最长 500.0 · 样本 3" in out, out
    assert "发现延迟 live" not in out, f"must not pretend it split without the column:\n{out}"


def test_an_empty_phase_is_unknown_not_live(tmp_path, capsys):
    """A blank/garbage phase is not evidence of a live discovery - it lands in its own bucket."""
    baseline, db = _fixture(tmp_path, ["live", "live", ""])
    out = _run(baseline, db, capsys)

    assert "中位 4.0 小时 · 最短 3.0 · 最长 5.0 · 样本 2" in out, out
    assert "相位未知" in out, out
    assert "样本 3" not in out, out


def test_phase_reading_is_case_insensitive_and_rejects_unknown_words():
    assert ba._phase_of({"discovery_phase": "LIVE"}) == "live"
    assert ba._phase_of({"discovery_phase": " Backfill "}) == "backfill"
    assert ba._phase_of({"discovery_phase": ""}) == "unknown"
    assert ba._phase_of({"discovery_phase": None}) == "unknown"
    assert ba._phase_of({}) == "unknown", "a missing column must not default to live"
    assert ba._phase_of({"discovery_phase": "batch"}) == "unknown"


def test_the_phase_rule_is_the_same_one_discovery_latency_uses():
    """`discovery_latency.py` is the instrument; this tool must not invent a different rule."""
    text = (TOOLS / "baseline_audit.py").read_text(encoding="utf-8")
    assert 'value in ("live", "backfill")' in text, "the phase vocabulary must match discovery_latency"
    assert "discovery_latency" in text, "the provenance of the rule must be written down next to it"
    assert '{"live": [], "backfill": [], "unknown": []}' in text, "live and backfill must be separate buckets"
