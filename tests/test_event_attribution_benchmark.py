"""Round113: deterministic, read-only pre-registration of blind event attribution cases."""
from __future__ import annotations

import hashlib
import json
import sqlite3

import pytest

from tools.validation import event_attribution_benchmark as bench


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _db(path):
    con = sqlite3.connect(path)
    con.execute("""
        CREATE TABLE intel_event(
            event_id TEXT PRIMARY KEY, source_id TEXT, event_type TEXT, title TEXT,
            summary TEXT, event_date TEXT, source_published_at TEXT,
            entities_json TEXT, evidence_json TEXT, extra_json TEXT)
    """)
    rows = []
    # Disjoint populations larger than CORE_N guarantee every enriched stratum
    # still has candidates after the core sample is removed.
    for i in range(450):
        rows.append((f"ev_a{i:04d}", "openfda_510k", "regulatory_approval",
                     f"Synthetic public record {i}", "Independent source context.", "2026-12-01", "2026-12-01",
                     json.dumps([{"name": f"Canonical Secret {i}", "role": "manufacturer",
                                  "raw": f"Alias Raw {i}", "identifier": f"grp_{i}", "resolved_by": "alias"}]),
                     json.dumps([{"url": f"https://example.test/k/{i}", "quote": f"official applicant Alias Raw {i}",
                                  "location": "fixture", "source_type": "openfda_510k"}]),
                     json.dumps({"k_number": f"K{i:06d}", "company_key": "prediction-side-leak"})))
    for i in range(450, 900):
        rows.append((f"ev_n{i:04d}", "news_test", "product_launch",
                     f"Synthetic news {i}", "Independent source context.", "2026-12-02", "2026-12-02",
                     json.dumps([{"name": f"News Party {i}", "role": "subject", "raw": f"News Party {i}",
                                  "identifier": None, "resolved_by": "verbatim"}]),
                     json.dumps([{"url": f"https://example.test/news/{i}", "quote": f"News Party {i} announced a launch"}]),
                     "{}"))
    for i in range(900, 1350):
        rows.append((f"ev_h{i:04d}", "uspto_patents", "patent",
                     f"Synthetic patent {i}", "Independent source context.", "2026-12-03", "2026-12-03",
                     json.dumps([{"name": f"Vendor Announces Partnership {i}", "role": "owner",
                                  "raw": f"Vendor Announces Partnership {i}", "identifier": None,
                                  "resolved_by": "verbatim"}]),
                     json.dumps([{"url": f"https://example.test/patent/{i}", "quote": f"assignee Vendor Announces Partnership {i}"}]),
                     "{}"))
    for i in range(1350, 1700):
        rows.append((f"ev_p{i:04d}", "usaspending_procurement", "procurement_award",
                     f"Synthetic award {i}", "Independent source context.", "2026-12-04", "2026-12-04",
                     json.dumps([{"name": f"Plain Supplier {i}", "role": "supplier",
                                  "raw": f"Plain Supplier {i}", "identifier": None,
                                  "resolved_by": "verbatim"}]),
                     json.dumps([{"url": f"https://example.test/award/{i}", "quote": f"Award supplier Plain Supplier {i}"}]),
                     "{}"))
    # Malformed and non-eligible rows stay outside the frame and are counted.
    rows.append(("ev_bad", "openfda_510k", "regulatory_approval", "broken", "", None, None, "{broken", "[]", "{}"))
    rows.append(("ev_missing", "openfda_maude", "safety_event", "missing manufacturer", "", None, None,
                 json.dumps([{"name": "（无厂商）", "role": "manufacturer", "raw": "", "identifier": None,
                              "resolved_by": "verbatim"}]), "[]", "{}"))
    rows.append(("ev_regulator", "bfarm_fsn", "safety_event", "regulator only", "", None, None,
                 json.dumps([{"name": "德国 BfArM", "role": "regulator", "raw": "", "identifier": None,
                              "resolved_by": "verbatim"},
                             {"name": "bfarm_fsn:1", "role": "notice", "raw": "1", "identifier": None,
                              "resolved_by": "verbatim"}]), "[]", "{}"))
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_preregistered_blind_sample_is_deterministic_readonly_and_opaque(tmp_path):
    db = tmp_path / "radar.db"
    _db(db)
    before = _sha(db)
    out1, out2 = tmp_path / "run1", tmp_path / "run2"
    manifest = bench.generate(db, out1)

    assert _sha(db) == before
    assert manifest["status"] == "PREREGISTERED_UNSCORED"
    assert manifest["gate_conclusion"]["enterprise_attribution_ge_99pct"] == "NOT_EVALUATED"
    frame = manifest["frame"]
    assert frame["events_total"] == 1703
    assert frame["events_with_named_primary_party"] == 1700
    assert frame["named_primary_party_occurrences"] == 1700
    assert frame["excluded_nonprimary_role_occurrences"] == 2
    assert frame["excluded_missing_or_placeholder_primary_occurrences"] == 1
    assert frame["malformed_entities_json_rows"] == 1
    assert frame["occurrences_with_canonical_identifier"] == 450
    assert frame["by_role"] == {"manufacturer": 450, "owner": 450, "subject": 450, "supplier": 350}
    sample = manifest["sample"]
    assert sample["core_probability"] == 384
    assert sample["risk_unique_total"] == 96
    assert sample["total_unique_cases"] == 480
    assert sample["by_group"] == {"core_probability": 384, "risk_enriched": 96}
    assert sample["risk_by_stratum_selected"] == {
        "R1_canonical_or_alias": 32, "R2_news_or_ir_party": 32,
        "R3_headline_fragment_pattern": 32,
    }

    paths = manifest["artifacts"]
    blind_path = out1 / paths["blind_cases_file"]
    sealed_path = out1 / paths["sealed_predictions_file"]
    assert _sha(blind_path) == paths["blind_cases_sha256"]
    assert _sha(sealed_path) == paths["sealed_predictions_sha256"]
    blind_text = blind_path.read_text(encoding="utf-8")
    blind = _load(blind_path)["cases"]
    sealed = _load(sealed_path)["predictions"]
    assert len(blind) == len(sealed) == 480
    assert {c["case_id"] for c in blind} == {p["case_id"] for p in sealed}
    assert len({c["case_id"] for c in blind}) == 480
    assert all(c["case_id"].startswith("ea_") and len(c["case_id"]) == 23 for c in blind)

    # Predictions, resolution method, risk stratum and prediction-side extra keys stay sealed.
    assert "Canonical Secret" not in blind_text
    assert "prediction-side-leak" not in blind_text
    assert "resolved_by" not in blind_text and '"identifier"' not in blind_text
    for case in blind:
        assert set(case) == {"case_id", "source_id", "event_type", "role", "raw_party_mention", "source_context", "review"}
        assert case["review"]["status"] == "unreviewed"
        assert case["review"]["reference_label"] == ""
    alias_case = next(c for c in blind if c["raw_party_mention"].startswith("Alias Raw"))
    assert alias_case["source_context"]["official_record_keys"]["k_number"].startswith("K")
    assert alias_case["source_context"]["evidence"][0]["url"].startswith("https://example.test/k/")
    assert any(str(p["prediction"]["name"]).startswith("Canonical Secret") for p in sealed)

    second = bench.generate(db, out2)
    assert (out2 / second["artifacts"]["blind_cases_file"]).read_bytes() == blind_path.read_bytes()
    assert (out2 / second["artifacts"]["sealed_predictions_file"]).read_bytes() == sealed_path.read_bytes()
    first_cmp, second_cmp = dict(manifest), dict(second)
    first_cmp.pop("created_at_utc")
    second_cmp.pop("created_at_utc")
    assert first_cmp == second_cmp

    with pytest.raises(FileExistsError):
        bench.generate(db, out1)
    assert _sha(db) == before


def test_sample_requires_full_core_frame(tmp_path):
    db = tmp_path / "small.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event(event_id TEXT,source_id TEXT,event_type TEXT,title TEXT,summary TEXT,event_date TEXT,source_published_at TEXT,entities_json TEXT,evidence_json TEXT,extra_json TEXT)")
    con.execute("INSERT INTO intel_event VALUES ('ev_1','x','y','t','s',NULL,NULL,?,'[]','{}')",
                (json.dumps([{"name": "A", "raw": "A", "role": "supplier"}]),))
    con.commit()
    con.close()
    with pytest.raises(ValueError, match="fewer than CORE_N=384"):
        bench.generate(db, tmp_path / "out")
    assert not (tmp_path / "out").exists()
