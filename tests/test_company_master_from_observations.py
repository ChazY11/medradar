"""Phase III (2026-12-29): company_master is built from observation company fields.

Regression: K250854 (Shenzhen Comen Medical Instruments) exists only as an observation (openfda_device),
never became an intel_event, and so is absent from company_index. P200041 belongs to OrbusNeich and
must stay a different company key.
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("company_master_under_test", ROOT / "tools" / "ops" / "company_master.py")
cm = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(cm)


def _db(tmp_path: Path) -> Path:
    conn = sqlite3.connect(tmp_path / "radar.db")
    conn.execute("CREATE TABLE observation (observation_id TEXT, source TEXT, first_observed_at TEXT, latest_version_id TEXT)")
    conn.execute("CREATE TABLE observation_version (version_id TEXT, payload TEXT)")
    rows = [
        ("o1", "openfda_device", "2026-11-17T00:14:17+00:00", {"applicant": "Shenzhen Comen Medical Instruments Co.,Ltd", "k_number": "K250854"}),
        ("o2", "openfda_pma", "2026-11-18T00:00:00+00:00", {"applicant": "OrbusNeich Medical (Shenzhen) Co., Ltd.", "pma": "P200041"}),
        ("o3", "openfda_recall", "2026-11-19T00:00:00+00:00", {"recalling_firm": "Shenzhen Comen Medical Instruments Co.,Ltd"}),
        ("o4", "openfda_maude", "2026-11-20T00:00:00+00:00", {"manufacturer": "Shenzhen Comen Medical Instruments Co.,Ltd"}),
    ]
    for i, (oid, source, seen, payload) in enumerate(rows):
        conn.execute("INSERT INTO observation VALUES (?,?,?,?)", (oid, source, seen, f"v{i}"))
        conn.execute("INSERT INTO observation_version VALUES (?,?)", (f"v{i}", json.dumps(payload)))
    conn.commit()
    conn.close()
    return tmp_path / "radar.db"


def test_comen_is_in_company_master_with_three_sources(tmp_path: Path):
    db = _db(tmp_path)
    built = cm.build(db)
    comen_key = cm.fold("Shenzhen Comen Medical Instruments Co.,Ltd")
    comen = next((c for c in built["companies"] if c["company_key"] == comen_key), None)
    assert comen is not None
    assert comen["observation_count"] == 3
    assert set(comen["sources"]) == {"openfda_device", "openfda_recall", "openfda_maude"}
    assert comen["first_seen"] == "2026-11-17"


def test_orbusneich_p200041_is_not_comen(tmp_path: Path):
    db = _db(tmp_path)
    built = cm.build(db)
    comen_key = cm.fold("Shenzhen Comen Medical Instruments Co.,Ltd")
    orb = next(c for c in built["companies"] if "OrbusNeich" in c["display_name"])
    assert orb["company_key"] != comen_key
    assert orb["observation_count"] == 1
    keys = {c["company_key"] for c in built["companies"]}
    assert "shenzhen" not in keys


def test_write_creates_company_master_table(tmp_path: Path):
    db = _db(tmp_path)
    built = cm.build(db)
    written = cm.write(db, built["companies"])
    conn = sqlite3.connect(db)
    n = conn.execute("select count(*) from company_master").fetchone()[0]
    conn.close()
    assert written == n == len(built["companies"]) == 2
