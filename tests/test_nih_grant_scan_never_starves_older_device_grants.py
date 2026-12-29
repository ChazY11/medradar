"""The scheduled NIH grant scan must not use a raw top-N before device filtering.

Measured read-only on production 2026-12-30: 5,418 nih_reporter observations;
the scheduled latest-400 window yielded only106 device-related projects,
latest-500 yielded133, while scanning all observations yielded1,086 eligible
projects. radar.db had291 nih events covering186 distinct project keys, all in
the full eligible set;80 of those keys were outside top400.

This fixture puts505 newer off-topic observations above5 older eligible device
grants, so the old default500 and scheduled400 both return zero events while
the uncapped scan returns all five.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from medradar.intelligence.events import research

ROOT = Path(__file__).resolve().parents[1]
FIXED_SEEN = "2026-12-09T00:00:00+00:00"


def _radar(path: Path, *, off_topic: int = 505, device: int = 5) -> Path:
    db = path / "radar.db"
    con = sqlite3.connect(db)
    con.executescript(
        """
        CREATE TABLE observation(
            observation_id TEXT, source TEXT, source_record_id TEXT, record_type TEXT,
            title TEXT, source_url TEXT, first_observed_at TEXT
        );
        CREATE TABLE observation_version(
            observation_id TEXT, version_seq INTEGER, payload TEXT
        );
        """
    )
    records = []
    for i in range(off_topic):
        day = (dt.date(2026, 1, 1) + dt.timedelta(days=i)).isoformat()
        records.append((f"obs-off-{i:04d}", f"5R01MH{100000 + i}", "Behavioral activation for adolescent depression, cohort "
                        + str(i), day))
    for i in range(device):
        day = (dt.date(2024, 12, 20) + dt.timedelta(days=i)).isoformat()
        records.append((f"obs-dev-{i:04d}", f"5R01DK{200000 + i}", f"Wearable ultrasound patch for hemodialysis fistula monitoring {i}", day))
    for observation_id, project, title, day in records:
        payload = {
            "agency": "National Institute of Biomedical Imaging and Bioengineering",
            "organization": f"TEST UNIVERSITY {observation_id}",
            "project_num": project, "award_notice_date": day, "award_amount": 425280,
            "fiscal_year": 2026, "project_start_date": day, "principal_investigators": ["DOE, JANE"],
        }
        con.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?)",
                    (observation_id, research.SOURCE_ID, "nih:" + project, "grant_award", title,
                     f"https://reporter.nih.gov/project-details/{observation_id}", FIXED_SEEN))
        con.execute("INSERT INTO observation_version VALUES (?,?,?)",
                    (observation_id, 1, json.dumps(payload)))
    con.commit()
    con.close()
    return db


def test_default_collect_scans_every_observation_and_keeps_only_device_grants(tmp_path):
    db = _radar(tmp_path)
    events, _ = research.collect(db)
    keys = {event.extra["project_num"] for event in events}
    assert len(events) == 5
    assert keys == {f"5R01DK{200000 + i}" for i in range(5)}
    assert all("Wearable ultrasound" in event.title for event in events)
    assert all(event.evidence[0].published_at == event.event_date for event in events)


def test_old_bounded_windows_starve_all_device_grants_and_explicit_limit_stays_bounded(tmp_path):
    db = _radar(tmp_path)
    old_schedule, _ = research.collect(db, limit=400)
    old_default, _ = research.collect(db, limit=500)
    bounded, _ = research.collect(db, limit=508)
    assert old_schedule == []
    assert old_default == []
    assert len(bounded) == 3, "explicit limit508 sees only the newest3 of5 older device grants"
    assert {event.extra["project_num"] for event in bounded} == {f"5R01DK{200000 + i}" for i in (2, 3, 4)}


def test_scan_cli_without_limit_returns_all_device_grants(tmp_path):
    db = _radar(tmp_path)
    script = str(ROOT / "tools" / "ops" / "scan_research.py")
    full = subprocess.run([sys.executable, script, "--db", str(db), "--dry"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    bounded = subprocess.run([sys.executable, script, "--db", str(db), "--dry", "--limit", "400"],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    assert full.returncode == 0, full.stderr
    assert bounded.returncode == 0, bounded.stderr
    assert "抽出 5 条 → 去重 5 条" in full.stdout
    assert "抽出 0 条 → 去重 0 条" in bounded.stdout


def test_scheduled_lane_no_longer_passes_the_starving_limit():
    script = (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    joined = script.replace("\\\n", " ")
    calls = [line for line in joined.splitlines() if "tools/ops/scan_research.py" in line and not line.lstrip().startswith("#")]
    assert len(calls) == 1
    call = " ".join(calls[0].split())
    assert "--limit" not in call
    assert 'scan_research.py --db "$DB" --store "$DB"' in call
