"""The projection must copy the current version of each observation, not its history.

Why this file exists
--------------------
`observation` holds identity and `observation_version` holds every payload ever seen, so a naive
join would write the oldest version last as often as the newest. The join pins
`v.version_id = o.latest_version_id` and this file is what makes that a fact rather than a comment.

Two other properties are pinned because the first draft got both wrong:

* the CP1252 repair has to happen here too. The first version of the projector had none, and
  projecting put **123** trade names carrying C1 control characters back into a table the JSONL path
  had already cleaned;
* a row without a pma_number is dropped rather than given a placeholder, because an invented
  identifier would be indistinguishable from a real one downstream.
"""

from __future__ import annotations

import json
import sqlite3

import pytest

from medradar.radar.project import ProjectionError, project

LEDGER_SCHEMA = """
CREATE TABLE observation (
    observation_id TEXT PRIMARY KEY, source TEXT, official_identifier TEXT,
    source_url TEXT, latest_version_id TEXT
);
CREATE TABLE observation_version (
    version_id TEXT, observation_id TEXT, payload TEXT, captured_at TEXT
);
"""


def _ledger(tmp_path, rows):
    """rows: (observation_id, official, url, [(version_id, payload_dict), ...], latest_version)."""
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.executescript(LEDGER_SCHEMA)
    for observation_id, official, url, versions, latest in rows:
        connection.execute(
            "INSERT INTO observation VALUES(?,?,?,?,?)",
            (observation_id, "openfda_pma", official, url, latest))
        for version_id, payload in versions:
            connection.execute(
                "INSERT INTO observation_version VALUES(?,?,?,?)",
                (version_id, observation_id, json.dumps(payload), "2026-12-05T00:00:00Z"))
    connection.commit()
    connection.close()
    return tmp_path


def _payload(**overrides):
    base = {"pma_number": "P030036", "supplement_number": "S163",
            "applicant": "Medtronic", "trade_name": "SelectSecure Lead",
            "product_code": "DXY", "decision_date": "2026-11-20",
            "advisory_committee_description": "Cardiovascular"}
    base.update(overrides)
    return base


def test_only_the_latest_version_is_projected(tmp_path):
    radar = _ledger(tmp_path, [(
        "o1", "P030036:S163", "https://example/1",
        [("v1", _payload(trade_name="OLD NAME")),
         ("v2", _payload(trade_name="NEW NAME"))],
        "v2",
    )])
    project(radar, tmp_path / "ref.db")
    connection = sqlite3.connect(tmp_path / "ref.db")
    names = [row[0] for row in connection.execute("SELECT trade_name FROM pma_approval")]
    connection.close()
    assert names == ["NEW NAME"]


def test_the_c1252_repair_runs_here_too(tmp_path):
    radar = _ledger(tmp_path, [(
        "o1", "P030036:S163", "https://example/1",
        [("v1", _payload(trade_name="AGENT\x99 Paclitaxel"))], "v1",
    )])
    project(radar, tmp_path / "ref.db")
    connection = sqlite3.connect(tmp_path / "ref.db")
    name = connection.execute("SELECT trade_name FROM pma_approval").fetchone()[0]
    connection.close()
    assert name == "AGENT™ Paclitaxel"
    assert not any("\x80" <= ch <= "\x9f" for ch in name)


def test_a_row_without_a_number_is_rejected_not_invented(tmp_path):
    radar = _ledger(tmp_path, [(
        "o1", "weird", "https://example/1",
        [("v1", _payload(pma_number=""))], "v1",
    )])
    report = project(radar, tmp_path / "ref.db")
    assert report["projected_rows"] == 0
    assert report["rejected"] == 1
    assert report["rejected_examples"][0]["reason"] == "no pma_number"


def test_the_source_url_is_carried_through(tmp_path):
    """A projected row must keep the locator it came from, or it cannot be checked."""
    radar = _ledger(tmp_path, [(
        "o1", "P030036:S163", "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma.cfm?id=P030036",
        [("v1", _payload())], "v1",
    )])
    project(radar, tmp_path / "ref.db")
    connection = sqlite3.connect(tmp_path / "ref.db")
    url, field = connection.execute(
        "SELECT source_url, source_field FROM pma_approval").fetchone()
    connection.close()
    assert "cfpma/pma.cfm?id=P030036" in url
    assert "P030036:S163" in field


def test_a_dry_run_leaves_the_table_alone(tmp_path):
    radar = _ledger(tmp_path, [(
        "o1", "P030036:S163", "https://example/1", [("v1", _payload())], "v1",
    )])
    db = tmp_path / "ref.db"
    report = project(radar, db, dry_run=True)
    assert report["projected_rows"] == 1
    assert report["dry_run"] is True
    assert not db.exists() or sqlite3.connect(db).execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE name='pma_approval'").fetchone()[0] == 0


def test_an_empty_ledger_is_a_state_not_a_crash(tmp_path):
    radar = _ledger(tmp_path, [])
    with pytest.raises(ProjectionError):
        project(radar, tmp_path / "ref.db")
