"""Generic FLAGSHIP-001 engine tests: synthetic product proves the pipeline is not FARAWAVE-only."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.flagship import load_seed, refresh, resolve, stable_hash, validate_contract, verify_contract


def _fixture(tmp_path: Path):
    seed = {
        "seed_version": "flagship-001.seed.v1", "slug": "TEST-01", "product_id": "FLAGSHIP-001-TEST",
        "title_zh": "ACME WIDGET 20 mm 测试器械", "title_en": "ACME WIDGET 20 mm Fixture Device",
        "identity": {"manufacturer": "Acme Robotics Corporation", "company": "Acme Fixture Inc.",
                     "brand": "ACME WIDGET", "family": "ACME WIDGET System", "product": "ACME WIDGET Device",
                     "variant_label": "20 mm", "size_mm": 20, "ref": "ACME-W20", "udi_di": "00000000000001",
                     "pma": "P999001", "product_code": "XYZ", "recall_numbers": ["Z-9999-0001"],
                     "clinical_trials": ["NCT99999999"], "system": "ACME Console System"},
        "negative_terms": ["NAV"],
        "other_observed_variants": [
            {"ref": "ACME-W30", "udi_di": "00000000000002", "reason": "other observed variant"},
            {"ref": "ACME-WNAV", "udi_di": "00000000000003", "reason": "NAV variant"},
        ],
        "acceptance": {"required_identifiers": {"ref": "ACME-W20", "udi_di": "00000000000001", "pma": "P999001", "product_code": "XYZ"},
                       "forbidden_target_variant_terms": ["NAV"], "required_trials": ["NCT99999999"],
                       "required_recalls": ["Z-9999-0001"],
                       "required_relations": ["variant_of","belongs_to_family","manufactured_by","part_of_system",
                                              "regulated_under","studied_in","subject_of_recall","candidate_patent"],
                       "system_scope_predicates": ["regulated_under","studied_in"],
                       "candidate_patent_predicate": "candidate_patent", "min_claims": 5, "required_spec_units": True},
        "sources": ["synthetic fixture"],
    }
    seed_path = tmp_path / "TEST-01.json"; seed_path.write_text(json.dumps(seed, ensure_ascii=False), encoding="utf-8")
    db_path = tmp_path / "reference_fixture.db"
    con = sqlite3.connect(str(db_path))
    con.executescript("""
    CREATE TABLE udi_device (di TEXT, device_key TEXT, brand_name TEXT, company_name TEXT, version_or_model TEXT, catalog_number TEXT, product_codes TEXT);
    CREATE TABLE pma_approval (pma_number TEXT, supplement_number TEXT, applicant TEXT, trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, decision_code TEXT, supplement_type TEXT, supplement_reason TEXT, advisory_committee TEXT, device_class TEXT, regulation_number TEXT, source_url TEXT);
    CREATE TABLE trial (nct_id TEXT, title TEXT, lead_sponsor TEXT, status TEXT, enrollment INTEGER, start_date TEXT, completion_date TEXT);
    CREATE TABLE fda_document (document_id INTEGER, product_id TEXT, submission_kind TEXT, source_url TEXT, sha256 TEXT, bytes INTEGER, pages INTEGER, text_chars INTEGER, text_state TEXT, title TEXT, fetched_at TEXT, licence_note TEXT);
    CREATE TABLE fda_document_section (section_id INTEGER, document_id INTEGER, section_name TEXT, heading_text TEXT, char_start INTEGER, char_end INTEGER, snippet TEXT, body TEXT);
    CREATE TABLE maude_failure_index (product_code TEXT, model_norm TEXT, brand_norm TEXT, event_type TEXT, date_received TEXT);
    """)
    for idx, (di, ref, brand) in enumerate((("00000000000001", "ACME-W20", "ACME WIDGET"),
                                             ("00000000000002", "ACME-W30", "ACME WIDGET"),
                                             ("00000000000003", "ACME-WNAV", "ACME WIDGET NAV")), start=1):
        con.execute("INSERT INTO udi_device VALUES (?,?,?,?,?,?,?)", (di, "di:" + di, brand, "ACME FIXTURE INC.", ref, ref, '["XYZ"]'))
    con.execute("INSERT INTO pma_approval VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("P999001", "", "Acme Fixture Inc.", "ACME WIDGET System", "Fixture generic", "XYZ", "2025-01-01", "APPR", None, None, "Cardiovascular", "3", None, "https://example.test/pma/P999001"))
    con.execute("INSERT INTO trial VALUES (?,?,?,?,?,?,?)",
                ("NCT99999999", "ACME WIDGET System Trial", "Acme Fixture Inc.", "COMPLETED", 100, "2023-01-01", "2024-01-01"))
    con.execute("INSERT INTO fda_document VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (1, "P999001", "pma_ssed", "https://example.test/ssed/P999001.pdf", "abc", 1000, 10, 5000, "extracted", "ACME WIDGET SSED P999001", "2025-01-01T00:00:00Z", "public"))
    con.execute("INSERT INTO fda_document_section VALUES (?,?,?,?,?,?,?,?)", (1, 1, "Device Description", "Device Description", 0, 100, "WIDGET 20 mm", "WIDGET 20 mm"))
    con.commit(); con.close()
    dossier = {
        "schema_version": "flagship-001.product.v1", "generated_at": "2026-01-01T00:00:00Z",
        "title_zh": seed["title_zh"], "title_en": seed["title_en"],
        "sources": [
            {"id": "S01", "title": "ACME official IFU", "url": "https://example.test/ifu.pdf", "publisher": "Acme", "type": "ifu", "evidence_grade": "A", "origin": "founder_seed+automated"},
            {"id": "S02", "title": "openFDA PMA P999001", "url": "https://example.test/pma/P999001", "publisher": "FDA", "type": "regulatory_database", "evidence_grade": "A", "origin": "new_automated"},
            {"id": "S03", "title": "ClinicalTrials.gov NCT99999999", "url": "https://example.test/nct/NCT99999999", "publisher": "NIH", "type": "clinical_trial_registry", "evidence_grade": "A", "origin": "new_automated"},
            {"id": "S04", "title": "openFDA Recall Z-9999-0001", "url": "https://example.test/recall/Z-9999-0001", "publisher": "FDA", "type": "recall", "evidence_grade": "A", "origin": "new_automated"},
            {"id": "S05", "title": "Google Patents WO2020000001A1", "url": "https://example.test/patent/WO2020000001A1", "publisher": "WIPO", "type": "patent", "evidence_grade": "E", "origin": "manual_or_partial"},
            {"id": "S07", "title": "MedRadar radar.db", "url": None, "publisher": "MedRadar", "type": "internal_database", "evidence_grade": "B", "origin": "existing_medradar_db"},
        ],
        "specifications": [
            {"parameter": "Diameter", "value": "20", "unit": "mm", "applies_to": "ACME WIDGET 20 mm", "condition": "IFU", "source": "S01", "grade": "A", "status": "fact"},
            {"parameter": "Working length", "value": "120", "unit": "cm", "applies_to": "ACME WIDGET 20 mm", "condition": "IFU", "source": "S01", "grade": "A", "status": "fact"},
            {"parameter": "Shaft size", "value": "8", "unit": "F", "applies_to": "ACME WIDGET 20 mm", "condition": "IFU", "source": "S01", "grade": "A", "status": "fact"},
        ],
        "system_components": [{"component": "ACME Console System", "role": "energy generator", "source": "S01", "grade": "A"}],
        "components_materials": {"disclosed": ["contains cobalt; CAS 7440-48-4 (IFU)"]},
        "premarket_verification": [{"category": "bench", "evidence": "bench summary", "grade": "B", "status": "partial"}],
        "clinical_trials": [{"nct": "NCT99999999", "acronym": "ACME-TEST", "title": "System trial", "status": "COMPLETED", "enrollment": 100,
                             "primary_safety": "safe", "primary_effectiveness": "effective", "limitations": "system-level only", "sources": ["S03"]}],
        "patent_candidates": [{"publication_number": "WO2020000001A1", "title": "Widget patent", "assignee": "Acme", "evidence_grade": "E", "status": "candidate only"}],
        "literature": [{"pmid": "12345678", "title": "Review", "journal": "J", "authors": "A", "relation": "review", "grade": "B", "source": "S01"}],
        "recalls": [{"number": "Z-9999-0001", "product": "ACME WIDGET", "udi_di": "00000000000001", "reason": "test reason", "sources": ["S04"], "batch_numbers": ["B1"], "event_date_initiated": "2025-01-01", "event_date_posted": "2025-01-02", "status": "Open"}],
        "postmarket_maude": {"search": "brand_name:ACME WIDGET", "total_at_query": 42, "caveat": "broad brand scope; not a failure rate", "sources": ["S07"]},
        "indications": {"original_approval": "approved 2025-01-01", "subsequent_labeling": ""},
        "unknowns": ["internal BOM"], "conflicts": [], "coverage_matrix": [],
    }
    dossier_path = tmp_path / "TEST-01.json.dossier"; dossier_path.write_text(json.dumps(dossier, ensure_ascii=False), encoding="utf-8")
    return seed, seed_path, db_path, dossier_path


def test_resolver_generic_ambiguity_exact_size_and_nav(tmp_path):
    seed, _, db, _ = _fixture(tmp_path)
    amb = resolve("ACME WIDGET", seed, str(db))
    assert amb["status"] == "ambiguous" and amb["selected"] is None
    assert len(amb["candidates"]) >= 3
    exact = resolve("ACME-W20", seed, str(db))
    assert exact["status"] == "resolved" and exact["selected"]["ref"] == "ACME-W20"
    sized = resolve("ACME WIDGET 20 mm", seed, str(db))
    assert sized["status"] == "resolved" and sized["selected"]["ref"] == "ACME-W20"
    wrong = resolve("ACME WIDGET 30 mm", seed, str(db))
    assert wrong["status"] == "ambiguous" and wrong["selected"] is None
    nav = resolve("ACME WIDGET NAV", seed, str(db))
    assert nav["status"] == "ambiguous" and nav["selected"] is None


def test_generic_pipeline_build_verify_and_idempotence(tmp_path):
    seed, seed_path, db, dossier = _fixture(tmp_path)
    out = tmp_path / "TEST-01.contract-v1.json"
    state = tmp_path / "TEST-01.run.json"
    report = refresh("TEST-01", seed_path=str(seed_path), reference_db=str(db), reference_snapshot="", radar_db="",
                     dossier=str(dossier), out_path=str(out), state_path=str(state), force=True)
    assert report["status"] == "completed", report
    assert report["verify"]["passed"], report["verify"]["checks"]
    contract = json.loads(out.read_text(encoding="utf-8"))
    validation = validate_contract(contract)
    assert validation["ok"], validation["errors"]
    assert len(contract["entities"]["ProductVariant"]) >= 3
    assert sum(1 for v in contract["entities"]["ProductVariant"] if v.get("is_target")) == 1
    assert contract["entities"]["RegulatorySubmission"]
    assert any(r["predicate"] == "regulated_under" and r["scope"] == "system" for r in contract["relationships"])
    h1 = stable_hash(contract)
    again = refresh("TEST-01", seed_path=str(seed_path), reference_db=str(db), reference_snapshot="", radar_db="",
                    dossier=str(dossier), out_path=str(out), state_path=str(state))
    assert again["status"] == "unchanged" and again["cached"] is True
    assert stable_hash(json.loads(out.read_text(encoding="utf-8"))) == h1
    forced = refresh("TEST-01", seed_path=str(seed_path), reference_db=str(db), reference_snapshot="", radar_db="",
                     dossier=str(dossier), out_path=str(out), state_path=str(state), force=True)
    contract2 = json.loads(out.read_text(encoding="utf-8"))
    assert stable_hash(contract2) == h1
    assert len(contract2["entities"]["ProductVariant"]) == len(contract["entities"]["ProductVariant"])
    assert len(contract2["claims"]) == len(contract["claims"])
    assert forced["status"] == "completed"


def test_farawave_contract_artifact_passes_seed_acceptance():
    seed = load_seed("FARAWAVE-01")
    artifact = ROOT / "docs" / "data" / "flagship" / "FARAWAVE-01.contract-v1.json"
    if not artifact.is_file():
        import pytest
        pytest.skip("FARAWAVE contract artifact not present in this checkout")
    contract = json.loads(artifact.read_text(encoding="utf-8"))
    report = verify_contract(contract, seed)
    assert report["passed"], [c for c in report["checks"] if not c["passed"]]
    assert report["checks_passed"] == report["checks_total"]
    assert contract["identity"]["target_variant_id"] == "variant:farawave-01"
