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
from medradar.flagship.sections import audit_document_sections
from medradar.flagship.candidates import scan_candidates, discover
from medradar.flagship.seeding import draft_seed_from_candidate, write_draft_seeds, promote_seed
from medradar.flagship.collect import build_snapshot
from medradar.flagship.seeds import validate_seed
from medradar.flagship.evidence import build_evidence_index
from medradar.flagship.pdf_extract import audit_pages, extract_spec_candidates, match_claims_to_pages
from medradar.flagship.checks import run_checks
from medradar.flagship.spec_schema import classify_parameter, groups_for, load_schemas
from medradar.flagship.report import build_markdown_report
from medradar.flagship.ui_export import build_ui_payload
from medradar.flagship.quality import summarize_contract
from medradar.flagship.index import build_index
from medradar.flagship.diff import diff_contracts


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
    ui = build_ui_payload(contract2)
    assert ui["schema"] == "flagship-001.ui.v1" and ui["identity"]["ref"] == "ACME-W20"
    md = build_markdown_report(contract2)
    assert "契约摘要" in md and "ACME" in md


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


def test_section_audit_quarantines_mismatched_and_extracts_clean():
    ref = {
        "fda_document": [{"document_id": 9, "product_id": "P999001", "title": "ACME WIDGET Pulsed Field Ablation Catheter", "pages": 5}],
        "fda_document_sections": {"count": 3, "sections": [
            {"document_id": 9, "section_id": 1, "section_name": "device_description", "heading_text": "DEVICE DESCRIPTION", "char_start": 0, "char_end": 120,
             "body_len": 120, "body": "ACME WIDGET is a 20 mm catheter with a 120 cm working length and 12F shaft."},
            {"document_id": 9, "section_id": 2, "section_name": "sterilization", "heading_text": "Sterilization", "char_start": 120, "char_end": 200,
             "body_len": 80, "body": "PMA P240030: unrelated document footer; ACME WIDGET sterilization."},
            {"document_id": 9, "section_id": 3, "section_name": "indications", "heading_text": "Indications", "char_start": 200, "char_end": 200, "body_len": 0, "body": ""},
        ]},
    }
    audit = audit_document_sections(ref)
    assert audit["usable_section_ids"] == [1]
    assert set(audit["quarantined_section_ids"]) == {2, 3}
    codes = {f["code"] for f in audit["findings"]}
    assert "section_pma_code_mismatch" in codes and "section_empty_body" in codes
    extracted = audit["extracted_spec_candidates"]
    assert any(x["value"] == "20" and x["unit"].lower() == "mm" for x in extracted)
    assert any(x["value"] == "120" and x["unit"].lower() == "cm" for x in extracted)
    assert all(x["confidence"] == "heuristic_unreviewed" for x in extracted)


def test_quality_summary_reports_real_gaps():
    artifact = ROOT / "docs" / "data" / "flagship" / "FARAWAVE-01.contract-v1.json"
    if not artifact.is_file():
        import pytest
        pytest.skip("FARAWAVE contract artifact not present")
    contract = json.loads(artifact.read_text(encoding="utf-8"))
    q = summarize_contract(contract)
    assert q["counts"]["claims"] == len(contract["claims"])
    assert q["data_quality"]["section_count"] >= 1
    assert q["data_quality"]["quarantined_sections"] >= 1
    assert q["gaps"]["claims_without_page_or_section"] == q["counts"]["claims"] - q["claims"]["with_page_or_section"]
    assert 0 <= q["claims"]["auto_sourced_ratio"] <= 1


def test_config_driven_candidate_scan(tmp_path):
    db_path = tmp_path / "scan_fixture.db"
    con = sqlite3.connect(str(db_path))
    con.executescript("""
    CREATE TABLE udi_device (device_key TEXT, di TEXT, brand_name TEXT, company_name TEXT, version_or_model TEXT, catalog_number TEXT, product_codes TEXT);
    CREATE VIRTUAL TABLE udi_brand_fts USING fts5(brand_name, tokenize='trigram');
    CREATE VIRTUAL TABLE udi_model_fts USING fts5(version_or_model, tokenize='trigram');
    CREATE TABLE pma_approval (pma_number TEXT, supplement_number TEXT, applicant TEXT, trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, decision_code TEXT);
    CREATE TABLE fda_510k_page (k_number TEXT, device_name TEXT, applicant TEXT, product_code TEXT, regulation TEXT);
    CREATE TABLE trial (nct_id TEXT, title TEXT, lead_sponsor TEXT, status TEXT, interventions TEXT);
    """)
    rows = [("di:1", "1", "ACME WIDGET", "ACME CORP", "AW20", "AW20", '["XYZ"]'),
            ("di:2", "2", "ACME WIDGET", "ACME CORP", "AW30", "AW30", '["XYZ"]'),
            ("di:3", "3", "OTHER BRAND", "OTHER CORP", "XX", "XX", '[]')]
    for r in rows:
        con.execute("INSERT INTO udi_device VALUES (?,?,?,?,?,?,?)", r)
        con.execute("INSERT INTO udi_brand_fts(rowid, brand_name) VALUES (last_insert_rowid(), ?)", (r[2],))
        con.execute("INSERT INTO udi_model_fts(rowid, version_or_model) VALUES (last_insert_rowid(), ?)", (r[4],))
    con.execute("INSERT INTO pma_approval VALUES ('P999001','', 'ACME CORP','ACME WIDGET','generic','XYZ','2025-01-01','APPR')")
    con.execute("INSERT INTO trial VALUES ('NCT99999999','ACME WIDGET trial','ACME CORP','COMPLETED','ACME WIDGET')")
    con.commit(); con.close()
    cfg = {"schema": "flagship-001.candidates.v1", "candidates": [{"number": "99", "slug": "ACME", "name": "Acme Widget", "queries": {"brand_fts": ["ACME"], "company_patterns": ["%acme%"], "model_fts": ["AW20"], "terms": ["ACME WIDGET"]}}]}
    result = scan_candidates(str(db_path), cfg)
    c = result["candidates"][0]
    assert len(c["udi_rows"]) == 2
    assert c["pma_samples"][0]["pma_number"] == "P999001"
    assert len(c["trial_samples"]) == 1
    assert scan_candidates(str(tmp_path / "missing.db"), cfg)["error"] == "reference_db_not_available"


def test_index_and_diff(tmp_path):
    seed = load_seed("FARAWAVE-01")
    artifact = ROOT / "docs" / "data" / "flagship" / "FARAWAVE-01.contract-v1.json"
    if not artifact.is_file():
        import pytest
        pytest.skip("FARAWAVE contract artifact not present")
    c = json.loads(artifact.read_text(encoding="utf-8"))
    idx_dir = tmp_path / "contracts"; idx_dir.mkdir()
    (idx_dir / artifact.name).write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
    idx = build_index(idx_dir)
    assert idx["summary"]["products"] == 1 and idx["products"][0]["slug"] == "farawave-01"
    changed = json.loads(json.dumps(c)); changed["claims"][0]["evidence_excerpt"] = "changed for diff test"
    d = diff_contracts(c, changed)
    assert d["change_type"] == "changed" and d["claims_changed"] == 1
    assert diff_contracts(c, c)["change_type"] == "unchanged"
    assert diff_contracts(None, c)["change_type"] == "created"


def test_discover_and_draft_seed_promotion(tmp_path):
    db_path = tmp_path / "disc.db"
    con = sqlite3.connect(str(db_path))
    con.executescript("""
    CREATE TABLE udi_device (device_key TEXT, di TEXT, brand_name TEXT, company_name TEXT, version_or_model TEXT, catalog_number TEXT, product_codes TEXT);
    CREATE VIRTUAL TABLE udi_brand_fts USING fts5(brand_name, tokenize='trigram');
    CREATE VIRTUAL TABLE udi_model_fts USING fts5(version_or_model, tokenize='trigram');
    """)
    for r in [("di:1", "1", "ACME WIDGET", "ACME CORP", "AW20", "AW20", '["XYZ"]'), ("di:2", "2", "ACME WIDGET", "ACME CORP", "AW30", "AW30", '["XYZ"]')]:
        con.execute("INSERT INTO udi_device VALUES (?,?,?,?,?,?,?)", r)
        con.execute("INSERT INTO udi_brand_fts(rowid, brand_name) VALUES (last_insert_rowid(), ?)", (r[2],))
        con.execute("INSERT INTO udi_model_fts(rowid, version_or_model) VALUES (last_insert_rowid(), ?)", (r[4],))
    con.commit(); con.close()
    amb = discover("ACME WIDGET", str(db_path))
    assert amb["status"] == "ambiguous" and len(amb["candidates"]) == 2
    one = discover("AW20", str(db_path))
    assert one["status"] == "candidate" and one["candidates"][0]["di"] == "1"
    cfg = {"candidates": [{"number": "99", "slug": "ACME-99", "name": "Acme Widget", "manufacturer": "Acme Corp", "target_ready_for_seed": True,
                           "anchors": {"udi_di": "1", "ref": "AW20", "brand_name": "ACME WIDGET", "product_codes": ["XYZ"]}, "observed_variants": [{"di": "2", "ref": "AW30"}]}]}
    cfg_path = tmp_path / "candidates.json"; cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    drafts = tmp_path / "drafts"; seeds = tmp_path / "seeds"; seeds.mkdir()
    res = write_draft_seeds(str(cfg_path), str(drafts))
    assert res["count"] == 1 and (drafts / "ACME-99.json").is_file()
    refused = promote_seed("ACME-99", draft_dir=str(drafts), seeds_dir=str(seeds), confirm=False, reviewer="")
    assert refused["status"] == "refused"
    ok = promote_seed("ACME-99", draft_dir=str(drafts), seeds_dir=str(seeds), confirm=True, reviewer="industry-agent")
    assert ok["status"] == "promoted" and (seeds / "ACME-99.json").is_file()
    promoted = json.loads((seeds / "ACME-99.json").read_text(encoding="utf-8"))
    assert promoted["seed_version"] == "flagship-001.seed.v1" and promoted["confirmation"]["status"] == "industry_confirmed"


def test_verify_rejects_claim_from_quarantined_section():
    artifact = ROOT / "docs" / "data" / "flagship" / "FARAWAVE-01.contract-v1.json"
    if not artifact.is_file():
        import pytest
        pytest.skip("FARAWAVE contract artifact not present")
    c = json.loads(artifact.read_text(encoding="utf-8"))
    seed = load_seed("FARAWAVE-01")
    q = ((c.get("data_quality") or {}).get("section_audit") or {}).get("quarantined_section_ids") or []
    if not q:
        import pytest
        pytest.skip("no quarantined sections in artifact")
    bad = json.loads(json.dumps(c))
    bad["claims"].append({"claim_id": "claim:quarantine-test", "subject_id": c["identity"]["target_variant_id"], "claim_type": "document_section_spec_candidate",
                          "value": "12", "unit": "F", "conditions": "test", "source_id": "S05", "source_ids": ["S05"], "source_url": None,
                          "page_or_section": f"section_id:{q[0]};section:test chars:0-1", "evidence_excerpt": "test", "match_method": "fda_document_section_regex",
                          "evidence_grade": "C", "verification_status": "candidate", "observed_at": "2026-12-19T00:00:00Z", "conflict_status": "none", "automation_origin": "AUTO_NEW"})
    rep = verify_contract(bad, seed)
    check = [x for x in rep["checks"] if x["name"] == "section_quarantine_respected"][0]
    assert check["passed"] is False and "claim:quarantine-test" in check["detail"]
    assert any("competitor_landscape" == cl.get("claim_type") for cl in c["claims"])
    assert any(r["predicate"] == "competes_with" for r in c["relationships"])


def test_build_snapshot_strips_section_bodies(tmp_path):
    seed, _, db, _ = _fixture(tmp_path)
    snap = build_snapshot(seed, str(db), None)
    assert len(snap["udi_device"]) == 3
    assert len(snap["pma_approval"]) == 1
    assert snap["fda_document_sections"]["count"] == 1
    for sec in snap["fda_document_sections"]["sections"]:
        assert "body" not in sec
    assert snap["metadata"]["queries"] == "read-only"


def test_seed_validation_fda_metadata_and_evidence_index():
    seed = load_seed("FARAWAVE-01")
    rep = validate_seed(seed)
    assert rep["ok"], rep["errors"]
    bad = json.loads(json.dumps(seed)); bad["other_observed_variants"].append({"ref": seed["identity"]["ref"], "udi_di": "x"})
    assert not validate_seed(bad)["ok"]
    artifact = ROOT / "docs" / "data" / "flagship" / "FARAWAVE-01.contract-v1.json"
    if not artifact.is_file():
        import pytest
        pytest.skip("FARAWAVE contract artifact not present")
    c = json.loads(artifact.read_text(encoding="utf-8"))
    assert any(cl.get("claim_type") == "fda_document_inventory" for cl in c["claims"])
    idx = build_evidence_index(c)
    assert idx["counts"]["claims"] == len(c["claims"])
    assert idx["counts"]["sources_with_claims"] > 0
    assert any(s["id"].startswith("DB-FDA-") for s in idx["sources"])


def test_pdf_page_candidates_and_claim_matching():
    pages = [(1, "FARAWAVE 31 mm catheter has 20 electrodes; shaft 12F."), (2, "Working length 115 cm; temps -29 to 60 °C.")]
    doc = {"doc_id": "TESTDOC", "product_id": "P999001", "title": "ACME WIDGET 31 mm catheter"}
    audit = audit_pages(pages, document=doc)
    assert audit["page_count"] == 2 and audit["pma_mismatch_pages"] == []
    cands = extract_spec_candidates(pages, document=doc)
    assert any(c["value"] == "31" and c["unit"].lower() == "mm" and c["page"] == 1 for c in cands)
    assert all(c["confidence"] == "heuristic_unreviewed" and c["review_status"] == "unreviewed" for c in cands)
    claims = [{"claim_id": "claim:1", "value": "31", "unit": "mm"}, {"claim_id": "claim:2", "value": "115", "unit": "cm"}, {"claim_id": "claim:3", "value": "9", "unit": "mm"}]
    matched = match_claims_to_pages(claims, pages, document_label="TESTDOC")
    assert matched["claim:1"] == ["TESTDOC p.1"] and matched["claim:2"] == ["TESTDOC p.2"]
    assert "claim:3" not in matched


def test_micra_av2_contract_artifact_passes_seed_acceptance():
    seed = load_seed("MICRA-AV2")
    artifact = ROOT / "docs" / "data" / "flagship" / "MICRA-AV2.contract-v1.json"
    if not artifact.is_file():
        import pytest
        pytest.skip("MICRA-AV2 contract artifact not present")
    contract = json.loads(artifact.read_text(encoding="utf-8"))
    rep = verify_contract(contract, seed)
    assert rep["passed"], [c for c in rep["checks"] if not c["passed"]]
    assert contract["product_id"] == "FLAGSHIP-001-02"
    assert any(c.get("claim_type") == "clinical_trial_candidate" for c in contract["claims"])
    assert any(c.get("claim_type") == "udi_record_attributes" for c in contract["claims"])


def test_micra_paper_maude_patent_boundaries():
    artifact = ROOT / "docs" / "data" / "flagship" / "MICRA-AV2.contract-v1.json"
    if not artifact.is_file():
        import pytest
        pytest.skip("MICRA-AV2 contract artifact not present")
    c = json.loads(artifact.read_text(encoding="utf-8"))
    assert len(c["entities"]["Publication"]) >= 18
    assert any(cl.get("claim_type") == "literature_index_record" for cl in c["claims"])
    maude = [cl for cl in c["claims"] if cl.get("claim_type") == "maude_index_brand_count"]
    assert maude and int(maude[0]["value"]) == 53
    assert "not variant-specific" in maude[0]["conditions"].lower() and "not a failure rate" in maude[0]["conditions"].lower()
    dist = [cl for cl in c["claims"] if cl.get("claim_type") == "maude_index_event_type_distribution"]
    assert dist and sum(int(x["n"]) for x in dist[0]["value"]["event_types"]) == 53
    assert all(x["event_type"] in ("Malfunction", "Injury", "Death") for x in dist[0]["value"]["event_types"])
    pat = [cl for cl in c["claims"] if cl.get("claim_type") == "patent_assignee_index_count"]
    assert pat and pat[0]["verification_status"] == "candidate"
    assert "not product-application confirmation" in pat[0]["conditions"]


def test_pdf_needs_ocr_and_cross_product_check():
    audit = audit_pages([(1, ""), (2, "short"), (3, "FARAWAVE 31 mm catheter with 20 electrodes")], document={"doc_id": "X", "product_id": "P999001", "title": "FARAWAVE catheter"})
    assert audit["needs_ocr_pages"] == [1, 2] and audit["requires_ocr"] is True
    res = run_checks(["FARAWAVE-01", "MICRA-AV2"]) if (ROOT / "docs" / "data" / "flagship" / "MICRA-AV2.contract-v1.json").is_file() else {"ok": True, "results": []}
    assert res["ok"]
    for r in res["results"]:
        assert r["ok"] and r["verify_passed"]


def test_spec_schema_and_report():
    assert "identity_dimensions" in groups_for("pulsed_field_ablation_catheter")
    assert classify_parameter("导管轴外径", "pulsed_field_ablation_catheter") == "shaft_mechanics"
    assert classify_parameter("型号/REF（31 mm）", "pulsed_field_ablation_catheter") == "identity_dimensions"
    assert classify_parameter("electrode count", "leadless_pacemaker") != ""
    artifact = ROOT / "docs" / "data" / "flagship" / "FARAWAVE-01.contract-v1.json"
    if artifact.is_file():
        c = json.loads(artifact.read_text(encoding="utf-8"))
        md = build_markdown_report(c)
        assert "契约摘要" in md and "页码/章节覆盖" in md and "FARAWAVE" in md


def test_contract_reference_validation_and_ui_export():
    artifact = ROOT / "docs" / "data" / "flagship" / "FARAWAVE-01.contract-v1.json"
    if not artifact.is_file():
        import pytest
        pytest.skip("FARAWAVE contract artifact not present")
    c = json.loads(artifact.read_text(encoding="utf-8"))
    assert validate_contract(c)["ok"]
    bad = json.loads(json.dumps(c)); bad["relationships"][0]["evidence_claim_ids"] = ["claim:missing"]
    rep = validate_contract(bad)
    assert not rep["ok"] and any("unknown evidence_claim_id" in e for e in rep["errors"])
    bad2 = json.loads(json.dumps(c)); bad2["claims"][0]["source_id"] = "S999"
    assert any("unknown source" in e for e in validate_contract(bad2)["errors"])
    ui = build_ui_payload(c)
    assert ui["schema"] == "flagship-001.ui.v1" and ui["specifications"] and ui["sources"]
