"""Curated canonical identifiers can be backfilled onto stored company entities safely."""
from __future__ import annotations

import json
import sqlite3

import pytest

from tools.ops import backfill_event_entity_identifiers as bf


def _entities(*items):
    return json.dumps(list(items), ensure_ascii=False)


def _fixture(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, title TEXT, entities_json TEXT, extra_json TEXT, updated_at TEXT)")
    rows = [
        ("ev1", "Medtronic recall", _entities(
            {"name": "Medtronic, Inc.", "raw": "Medtronic, Inc.", "role": "manufacturer", "identifier": None, "resolved_by": "verbatim"},
            {"name": "FDA", "raw": "FDA", "role": "regulator", "identifier": None, "resolved_by": "verbatim"}), "{}", "old"),
        ("ev2", "unknown subsidiary", _entities(
            {"name": "Uncharted Surgical Robotics, Inc.", "raw": "Uncharted Surgical Robotics, Inc.", "role": "manufacturer", "identifier": None, "resolved_by": "verbatim"}), "{}", "old"),
        ("ev3", "already identified", _entities(
            {"name": "Medtronic", "raw": "Medtronic", "role": "manufacturer", "identifier": "custom", "resolved_by": "mapping"}), "{}", "old"),
        ("ev4", "deal", _entities(
            {"name": "Boston Scientific Corporation", "raw": "Boston Scientific Corporation", "role": "acquirer", "identifier": None, "resolved_by": "verbatim"},
            {"name": "Abbott Medical", "raw": "Abbott Medical", "role": "target", "identifier": None, "resolved_by": "verbatim"}), "{}", "old"),
        ("ev5", "bad json", "{oops", "{}", "old"),
        ("ev6", "not list", json.dumps({"name": "Medtronic"}), "{}", "old"),
        ("ev7", "regulator role", _entities(
            {"name": "Medtronic", "raw": "Medtronic", "role": "regulator", "identifier": None, "resolved_by": "verbatim"}), "{}", "old"),
        ("ev8", "mapping without id", _entities(
            {"name": "Medtronic", "raw": "Medtronic", "role": "manufacturer", "identifier": None, "resolved_by": "mapping"}), "{}", "old"),
        ("ev9", "raw empty name known", _entities(
            {"name": "Stryker Corporation", "raw": "", "role": "subject", "identifier": "", "resolved_by": "verbatim"}), "{}", "old"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", rows)
    con.commit()
    con.close()


def _rows(path):
    con = sqlite3.connect(path)
    rows = {r[0]: r for r in con.execute("SELECT event_id,title,entities_json,extra_json,updated_at FROM intel_event")}
    con.close()
    return rows


def test_dry_run_reports_only_curated_company_entities_and_does_not_write(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    before = db.read_bytes()
    r = bf.run(db)
    assert db.read_bytes() == before and r["mode"] == "dry-run"
    assert (r["scanned_events"], r["changed_events"], r["changed_entities"]) == (9, 3, 4)
    assert r["already_identified_entities"] == 1
    assert (r["identified_events_before"], r["identified_events_after"]) == (1, 4)
    assert (r["identified_entities_before"], r["identified_entities_after"]) == (1, 5)
    assert r["invalid_json_events"] == 1 and r["nonlist_entities_events"] == 1
    assert r["by_role"] == {"acquirer": 1, "manufacturer": 1, "target": 1, "subject": 1}
    assert r["by_identifier"] == {"medtronic": 1, "boston scientific": 1, "abbott": 1, "stryker": 1}
    assert [s["event_id"] for s in r["sample_changes"]] == ["ev1", "ev4", "ev9"]


def test_apply_backs_up_first_changes_only_identifier_and_is_idempotent(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    old = _rows(db)
    with pytest.raises(ValueError):
        bf.run(db, apply=True)
    existing = tmp_path / "exists.db"
    existing.write_bytes(b"x")
    with pytest.raises(FileExistsError):
        bf.run(db, apply=True, backup=existing)
    backup = tmp_path / "before.db"
    r = bf.run(db, apply=True, backup=backup)
    assert backup.is_file() and r["changed_entities"] == 4
    bcon = sqlite3.connect(backup)
    backed = {x[0]: x[1] for x in bcon.execute("SELECT event_id,entities_json FROM intel_event")}
    bcon.close()
    new = _rows(db)
    # Backup is the original state; non-entity columns and all event ids stayed identical.
    assert backed["ev1"] == old["ev1"][2]
    assert new["ev1"][2] != old["ev1"][2]
    assert {k: v[:2] + v[3:] for k, v in new.items()} == {k: v[:2] + v[3:] for k, v in old.items()}

    med = json.loads(new["ev1"][2])
    assert med[0]["name"] == "Medtronic, Inc." and med[0]["raw"] == "Medtronic, Inc."
    assert med[0]["identifier"] == "medtronic" and med[0]["resolved_by"] == "alias"
    assert med[1] == {"name": "FDA", "raw": "FDA", "role": "regulator", "identifier": None, "resolved_by": "verbatim"}
    for eid in ("ev2", "ev3", "ev7", "ev8"):
        assert new[eid] == old[eid]
    deal = json.loads(new["ev4"][2])
    assert [(e["role"], e["identifier"]) for e in deal] == [("acquirer", "boston scientific"), ("target", "abbott")]
    assert json.loads(new["ev9"][2])[0]["identifier"] == "stryker"
    again = bf.run(db, apply=True, backup=tmp_path / "before2.db")
    assert again["changed_events"] == 0 and again["changed_entities"] == 0
    assert again["already_identified_entities"] == 5
    assert (again["identified_events_before"], again["identified_events_after"]) == (4, 4)
    assert (again["identified_entities_before"], again["identified_entities_after"]) == (5, 5)
    # Evidence before apply remains available at the backup path.
    assert existing.read_bytes() == b"x"


def test_cli_json_reports_dry_run(tmp_path, capsys):
    db = tmp_path / "radar.db"
    _fixture(db)
    assert bf.main(["--db", str(db), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "dry-run" and payload["changed_entities"] == 4
    with pytest.raises(SystemExit):
        bf.main(["--db", str(db), "--apply"])


def test_unknown_raw_falls_back_to_exact_curated_normalized_name_without_rewriting():
    entities = [
        {"name": "春立医疗", "raw": "688236 春立医疗", "role": "subject",
         "identifier": None, "resolved_by": "verbatim"},
        {"name": "Unknown", "raw": "Unknown Legal Entity", "role": "subject",
         "identifier": None, "resolved_by": "verbatim"},
    ]
    enriched, changed = bf.enrich_entities(entities)
    assert changed == [("subject", "chunli medical")]
    assert enriched[0]["identifier"] == "chunli medical" and enriched[0]["resolved_by"] == "alias"
    assert enriched[0]["raw"] == "688236 春立医疗" and enriched[0]["name"] == "春立医疗"
    assert enriched[1] == entities[1]
