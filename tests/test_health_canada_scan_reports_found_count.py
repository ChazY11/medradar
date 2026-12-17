from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_health_canada_scanner_prints_the_count_step_reads_as_found():
    text = (ROOT / "tools" / "ops" / "scan_health_canada.py").read_text(encoding="utf-8")
    assert '合计 {len(events)} 命中' in text, (
        "scan_events.sh reads found from '合计 N 命中' or '去重后 N 条'; without it "
        "events_scan.jsonl records found=0 for a successful scan")
