"""The scheduled procurement scan must cover every eligible award.

Measured read-only on production 2026-12-30: medradar.sqlite had 1,218 awards
with both supplier and buyer, radar.db had 328 procurement events, and the
scheduled `--limit 300` window ordered by contract_value DESC covered exactly
the 300 already repaired events. The other 28 existing events were outside the
window and all 28 still carried the stale snapshot evidence timestamp.
"""
from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path

from medradar.intelligence.events import procurement

ROOT = Path(__file__).resolve().parents[1]


def _warehouse(path: Path, rows: int = 305) -> Path:
    db = path / "medradar.sqlite"
    con = sqlite3.connect(db)
    con.execute(
        """CREATE TABLE procurement_awards(
            procurement_id TEXT, buyer TEXT, buyer_subagency TEXT, supplier TEXT,
            company_key TEXT, product_category TEXT, naics_code TEXT, contract_value REAL,
            currency TEXT, announcement_date TEXT, award_date TEXT, period_start TEXT,
            period_end TEXT, country TEXT, original_source TEXT, source_url TEXT,
            available_at TEXT, retrieved_at TEXT, pit_usable INTEGER, data_quality TEXT,
            match_confidence REAL, matched_alias INTEGER, payload TEXT
        )"""
    )
    records = []
    for i in range(rows):
        records.append((
            f"AWARD-{i:04d}", f"Buyer {i:03d}", "Subagency", f"Supplier {i:03d}", "", "Electromedical",
            "", float(100_000 + i), "USD", "", "", f"2026-01-{(i % 28) + 1:02d}", "", "US", "test",
            f"https://example.test/awards/AWARD-{i:04d}", "2026-12-08T12:18:34Z", "", 1, "", 1, 1,
            '{"last_modified_date":"2026-10-20 07:51:41"}',
        ))
    con.executemany(
        "INSERT INTO procurement_awards VALUES (" + ",".join("?" * 23) + ")",
        records,
    )
    con.commit()
    con.close()
    return db


def test_default_collect_covers_awards_below_the_old_top_300_value_cutoff(tmp_path):
    db = _warehouse(tmp_path)
    events = procurement.collect(db)
    ids = {event.entities[0].name for event in events}
    assert len(events) == 305
    assert len(ids) == 305
    assert "AWARD-0000" in ids, "the lowest-value eligible award must not be starved"
    assert "AWARD-0304" in ids
    assert all(event.source_published_at == event.evidence[0].published_at == "2026-10-20T07:51:41Z" for event in events)


def test_an_explicit_limit_remains_a_deterministic_bounded_sample(tmp_path):
    db = _warehouse(tmp_path)
    events = procurement.collect(db, limit=300)
    ids = {event.entities[0].name for event in events}
    assert len(events) == 300
    assert "AWARD-0000" not in ids
    assert "AWARD-0304" in ids
    assert "AWARD-0005" in ids


def test_scan_cli_without_limit_scans_the_full_eligible_set(tmp_path):
    db = _warehouse(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "ops" / "scan_procurement.py"),
         "--intel-db", str(db), "--dry"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert "采购 305 条 · 事件 305 条" in proc.stdout


def test_scheduled_lane_no_longer_passes_the_starving_limit():
    script = (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    joined = script.replace("\\\n", " ")
    calls = [line for line in joined.splitlines() if "tools/ops/scan_procurement.py" in line and not line.lstrip().startswith("#")]
    assert len(calls) == 1
    call = " ".join(calls[0].split())
    assert "--limit" not in call
    assert 'scan_procurement.py --intel-db "${MEDRADAR_HOME:-$RADAR}/data/medradar.sqlite" --store "$DB"' in call
