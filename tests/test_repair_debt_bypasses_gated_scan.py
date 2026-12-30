"""Cadence may defer new discovery, never deterministic repair of stored rows."""
from __future__ import annotations

import json
from pathlib import Path
import sqlite3

import pytest

from medradar.intelligence.events import cadence
from medradar.intelligence.events.repair_debt import (
    CANONICAL_BLANK_BUT_DERIVABLE,
    PATENT_MISSING_GRANT_DATE,
    inspect_repair_debt,
)
from medradar.intelligence.events.schema import canonical_event_id
from tools.ops.source_cadence import main


def _fixture(path: Path) -> None:
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, source_id TEXT, evidence_json TEXT, "
        "source_published_at TEXT, extra_json TEXT, canonical_event_id TEXT)"
    )
    con.execute(
        "CREATE TABLE observation(observation_id TEXT PRIMARY KEY, source TEXT, source_record_id TEXT, "
        "record_type TEXT, title TEXT, source_url TEXT, first_observed_at TEXT)"
    )
    con.execute("CREATE TABLE observation_version(observation_id TEXT, version_seq INTEGER, payload TEXT)")
    patent_extra = {"date_basis": "patent_date"}
    rows = [
        ("p_repair", "uspto_patents", json.dumps([{"source_type": "patent_registry", "published_at": None}]),
         "2026-09-09", json.dumps(patent_extra), None),
        ("p_good", "uspto_patents", json.dumps([{"source_type": "patent_registry", "published_at": "2026-09-09"}]),
         "2026-09-09", json.dumps(patent_extra), None),
        ("p_unknown_date", "uspto_patents", json.dumps([{"source_type": "patent_registry", "published_at": None}]),
         None, json.dumps(patent_extra), None),
        ("n_repair", "nih_reporter", json.dumps([{"source_type": "nih_reporter", "published_at": None}]),
         None, json.dumps({"project_num": "1ZIANS009423-07", "observation_id": "obs_nih_repair"}), None),
        ("n_good", "nih_reporter", json.dumps([{"source_type": "nih_reporter", "published_at": None}]),
         None, json.dumps({"project_num": "1ZIANS009423-07"}), "cev_existing"),
        ("other", "sec_edgar", json.dumps([{"source_type": "sec_8k", "published_at": None}]),
         None, json.dumps({"project_num": "5R01MH132746-03"}), None),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?)", rows)
    payload = {
        "organization": "Example Medical University", "project_num": "1ZIANS009423-07",
        "award_notice_date": "2026-09-01", "project_start_date": "2026-09-01",
        "award_amount": "123456", "agency": "National Institute of Neurological Disorders and Stroke",
        "fiscal_year": 2026, "principal_investigators": ["Ada Example"],
    }
    con.execute(
        "INSERT INTO observation VALUES (?,?,?,?,?,?,?)",
        ("obs_nih_repair", "nih_reporter", "1ZIANS009423-07", "grant_award",
         "Wearable ultrasound sensor for monitoring vascular access",
         "https://reporter.nih.gov/project-details/example", "2026-12-09T15:21:54+00:00"),
    )
    con.execute("INSERT INTO observation_version VALUES (?,?,?)", ("obs_nih_repair", 1, json.dumps(payload)))
    con.commit()
    con.close()


def _add_nih_observation(db: Path, observation_id: str, project_num: str, title: str, notice: str) -> None:
    con = sqlite3.connect(db)
    payload = {
        "organization": "Example Medical University", "project_num": project_num,
        "award_notice_date": notice, "project_start_date": notice,
        "award_amount": "100000", "agency": "National Institute of Neurological Disorders and Stroke",
        "fiscal_year": 2026, "principal_investigators": ["Ada Example"],
    }
    con.execute(
        "INSERT INTO observation VALUES (?,?,?,?,?,?,?)",
        (observation_id, "nih_reporter", project_num, "grant_award", title,
         f"https://reporter.nih.gov/project-details/{observation_id}", "2026-12-09T15:21:54+00:00"),
    )
    con.execute("INSERT INTO observation_version VALUES (?,?,?)", (observation_id, 1, json.dumps(payload)))
    con.commit()
    con.close()


def test_patent_probe_counts_only_rows_with_known_grant_date(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    before = db.read_bytes()
    report = inspect_repair_debt(db, "uspto_patents")
    assert report["rows_scanned"] == 3
    assert report["repairable_rows"] == 1
    assert report["rules"] == {PATENT_MISSING_GRANT_DATE: 1}
    assert db.read_bytes() == before, "probe must stay read-only"


def test_nih_probe_counts_derivable_canonical_but_not_undated_unknowns(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    before = db.read_bytes()
    report = inspect_repair_debt(db, "nih_grants")
    assert report["rows_scanned"] == 2
    assert report["repairable_rows"] == 1
    assert report["rules"] == {CANONICAL_BLANK_BUT_DERIVABLE: 1}
    assert report["rescan_unreachable_derivable_rows"] == 0
    assert report["canonical_duplicate_of_stored_winner_rows"] == 0
    assert db.read_bytes() == before, "probe must stay read-only"
    assert inspect_repair_debt(db, "news_mdo")["repairable_rows"] == 0


def test_nih_probe_excludes_derivable_rows_a_full_rescan_never_emits(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    con = sqlite3.connect(db)
    extra_off_topic = {"project_num": "5R01HD000001-01", "observation_id": "obs_offtopic"}
    extra_outranked = {"project_num": "1ZIANS009423-07", "observation_id": "obs_older_same_project"}
    con.executemany(
        "INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
        [
            ("n_offtopic", "nih_reporter", "[]", None, json.dumps(extra_off_topic), None),
            ("n_outranked", "nih_reporter", "[]", None, json.dumps(extra_outranked), None),
        ],
    )
    con.commit()
    con.close()
    _add_nih_observation(db, "obs_offtopic", "5R01HD000001-01",
                         "Community behavioral counseling for families", "2026-09-02")
    # Older grant notice for the same project key loses per-project dedup to obs_nih_repair.
    _add_nih_observation(db, "obs_older_same_project", "1ZIANS009423-07",
                         "Wearable ultrasound sensor for monitoring vascular access", "2026-08-01")
    before = db.read_bytes()
    report = inspect_repair_debt(db, "nih_grants")
    assert report["rows_scanned"] == 4
    assert report["repairable_rows"] == 1
    assert report["rules"] == {CANONICAL_BLANK_BUT_DERIVABLE: 1}
    assert report["rescan_unreachable_derivable_rows"] == 2
    assert report["canonical_duplicate_of_stored_winner_rows"] == 0
    assert db.read_bytes() == before


def test_nih_probe_separates_blank_shadowed_by_same_canonical_stored_winner(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    derived = canonical_event_id({"project_num": "1ZIANS009423-07"})
    con = sqlite3.connect(db)
    con.execute("UPDATE intel_event SET canonical_event_id=? WHERE event_id='n_good'", (derived,))
    con.commit()
    con.close()
    before = db.read_bytes()
    report = inspect_repair_debt(db, "nih_grants")
    assert report["rows_scanned"] == 2
    assert report["repairable_rows"] == 0
    assert report["rules"] == {}
    assert report["rescan_unreachable_derivable_rows"] == 0
    assert report["canonical_duplicate_of_stored_winner_rows"] == 1
    assert db.read_bytes() == before


def test_nih_gate_skips_when_only_blank_shadowed_by_stored_winner_remains(tmp_path, capsys):
    db, config = _gate_env(tmp_path)
    derived = canonical_event_id({"project_num": "1ZIANS009423-07"})
    con = sqlite3.connect(db)
    con.execute("UPDATE intel_event SET canonical_event_id=? WHERE event_id='n_good'", (derived,))
    con.commit()
    con.close()
    assert main(["--base", str(tmp_path), "--gate", "nih_grants", "--config", str(config),
                 "--store", str(db), "--repair-debt"]) == 3
    entry = cadence.load(cadence.store_path(tmp_path))["nih_grants"]
    assert (entry["round"], entry["last_decision"]) == (11, "skip")
    assert "forced_reason" not in entry
    assert "跳过" in capsys.readouterr().out


def _gate_env(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    config = tmp_path / "cadence.toml"
    config.write_text("uspto_patents = 24\nnih_grants = 24\n", encoding="utf-8")
    cadence.save(cadence.store_path(tmp_path), {"uspto_patents": {"round": 10, "last_decision": "skip"},
                                               "nih_grants": {"round": 10, "last_decision": "skip"}})
    return db, config


def test_debt_forces_run_and_repeats_until_fixed_then_restores_cadence(tmp_path, capsys):
    db, config = _gate_env(tmp_path)
    args = ["--base", str(tmp_path), "--gate", "uspto_patents", "--config", str(config),
            "--store", str(db), "--repair-debt"]
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "repair-debt" in out and "1 rows" in out
    entry = cadence.load(cadence.store_path(tmp_path))["uspto_patents"]
    assert (entry["round"], entry["last_decision"]) == (11, "run")
    assert PATENT_MISSING_GRANT_DATE in entry["forced_reason"]

    # Still broken: the next round must retry rather than wait for round 24.
    assert main(args) == 0
    assert cadence.load(cadence.store_path(tmp_path))["uspto_patents"]["round"] == 12

    con = sqlite3.connect(db)
    con.execute(
        "UPDATE intel_event SET evidence_json=? WHERE event_id='p_repair'",
        (json.dumps([{"source_type": "patent_registry", "published_at": "2026-09-09"}]),),
    )
    con.commit()
    con.close()
    assert main(args) == 3
    entry = cadence.load(cadence.store_path(tmp_path))["uspto_patents"]
    assert (entry["round"], entry["last_decision"]) == (13, "skip")
    assert "forced_reason" not in entry
    assert "跳过" in capsys.readouterr().out


def test_nih_canonical_debt_forces_full_rescan_before_scheduled_round(tmp_path, capsys):
    db, config = _gate_env(tmp_path)
    assert main(["--base", str(tmp_path), "--gate", "nih_grants", "--config", str(config),
                 "--store", str(db), "--repair-debt"]) == 0
    assert "canonical_stored_blank_but_derivable=1" in capsys.readouterr().out
    entry = cadence.load(cadence.store_path(tmp_path))["nih_grants"]
    assert (entry["round"], entry["last_decision"]) == (11, "run")
    assert CANONICAL_BLANK_BUT_DERIVABLE in entry["forced_reason"]


def test_nih_gate_skips_when_only_unreachable_derivable_blanks_remain(tmp_path, capsys):
    db, config = _gate_env(tmp_path)
    con = sqlite3.connect(db)
    con.execute("UPDATE intel_event SET canonical_event_id='cev_existing' WHERE event_id='n_repair'")
    con.execute(
        "INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
        ("n_outranked", "nih_reporter", "[]", None,
         json.dumps({"project_num": "1ZIANS009423-07", "observation_id": "obs_older_same_project"}), None),
    )
    con.commit()
    con.close()
    _add_nih_observation(db, "obs_older_same_project", "1ZIANS009423-07",
                         "Wearable ultrasound sensor for monitoring vascular access", "2026-08-01")
    assert main(["--base", str(tmp_path), "--gate", "nih_grants", "--config", str(config),
                 "--store", str(db), "--repair-debt"]) == 3
    entry = cadence.load(cadence.store_path(tmp_path))["nih_grants"]
    assert (entry["round"], entry["last_decision"]) == (11, "skip")
    assert "forced_reason" not in entry
    assert "跳过" in capsys.readouterr().out


def test_nih_probe_observation_read_failure_is_not_silently_zero(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    con = sqlite3.connect(db)
    con.execute("DROP TABLE observation_version")
    con.commit()
    con.close()
    with pytest.raises(RuntimeError, match="读不到观测表"):
        inspect_repair_debt(db, "nih_grants")


def test_broken_repair_probe_fails_open_and_is_visible(tmp_path, capsys):
    config = tmp_path / "cadence.toml"
    config.write_text("uspto_patents = 24\n", encoding="utf-8")
    cadence.save(cadence.store_path(tmp_path), {"uspto_patents": {"round": 10}})
    assert main(["--base", str(tmp_path), "--gate", "uspto_patents", "--config", str(config),
                 "--store", str(tmp_path / "missing.db"), "--repair-debt"]) == 0
    assert "probe failed: FileNotFoundError" in capsys.readouterr().out
    entry = cadence.load(cadence.store_path(tmp_path))["uspto_patents"]
    assert (entry["round"], entry["last_decision"]) == (11, "run")


def test_shell_wires_read_only_probe_and_prints_override():
    root = Path(__file__).resolve().parents[1]
    text = (root / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    assert '--config "$REL/deploy/intel/cadence.toml" --store "$DB" --repair-debt' in text
    assert "cadence repair-debt override: $name" in text
    assert text.count('--repair-debt >> "$WORK/cadence.log"') == 1
