"""Round114: blind-review integrity and preregistered attribution scoring."""
from __future__ import annotations

import copy
import hashlib
import json
import sqlite3

import pytest

from tools.validation import event_attribution_benchmark as bench
from tools.validation import score_event_attribution as score


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fixture(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute("""
        CREATE TABLE intel_event(
            event_id TEXT PRIMARY KEY, source_id TEXT, event_type TEXT, title TEXT,
            summary TEXT, event_date TEXT, source_published_at TEXT,
            entities_json TEXT, evidence_json TEXT, extra_json TEXT)
    """)
    rows = []
    for i in range(450):
        rows.append((f"ev_{i:04d}", "openfda_510k", "regulatory_approval",
                     f"Fixture approval {i}", "Independent fixture context", "2026-12-01", "2026-12-01",
                     json.dumps([{"name": f"Fixture Company {i}", "role": "manufacturer",
                                  "raw": f"Fixture Company {i}", "identifier": None, "resolved_by": "verbatim"}]),
                     json.dumps([{"url": f"https://example.test/record/{i}", "quote": f"applicant Fixture Company {i}"}]),
                     "{}"))
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    out = tmp_path / "registered"
    manifest = bench.generate(db, out)
    prefix = bench.PREFIX
    return (out / f"{prefix}_manifest.json", out / f"{prefix}_blind_cases.json",
            out / f"{prefix}_sealed_predictions.json", manifest)


def _write_reviewed(path, original, predictions, updater):
    payload = copy.deepcopy(original)
    pred = {p["case_id"]: p["prediction"] for p in predictions["predictions"]}
    for case in payload["cases"]:
        updater(case, pred[case["case_id"]])
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def _complete(case, prediction, *, kind="enterprise", label=None):
    case["review"] = {
        "status": "complete",
        "organization_kind": kind,
        "reference_label": prediction["name"] if label is None else label,
        "group_or_parent_label": "",
        "reviewer_id": "fixture-independent-reviewer",
        "reviewed_at": "2026-12-30T13:10:00Z",
        "evidence_urls": ["https://example.test/independent-registry/" + case["case_id"]],
        "notes": "synthetic test label",
    }


def test_unreviewed_stays_not_evaluated_and_scorer_is_readonly(tmp_path):
    manifest_path, blind_path, sealed_path, manifest = _fixture(tmp_path)
    reviewed = tmp_path / "reviewed_unreviewed.json"
    reviewed.write_bytes(blind_path.read_bytes())
    before = {p: _sha(p) for p in (manifest_path, blind_path, sealed_path, reviewed)}
    result = score.score_files(manifest_path, reviewed)
    assert {p: _sha(p) for p in before} == before
    assert result["integrity"]["inputs_modified_by_scorer"] is False
    assert result["integrity"]["original_blind_sha256_verified"] == manifest["artifacts"]["blind_cases_sha256"]
    assert result["integrity"]["reviewed_cases_sha256"] == _sha(reviewed)
    assert result["core_probability"]["total"] == 384
    assert result["core_probability"]["unreviewed"] == 384
    assert result["core_probability"]["enterprise_target_accuracy"] is None
    assert result["gate_enterprise_attribution_ge_99pct"]["status"] == "NOT_EVALUATED"


def test_all_384_correct_core_cases_pass_with_wilson_lower_bound(tmp_path):
    manifest_path, blind_path, sealed_path, manifest = _fixture(tmp_path)
    original, predictions = json.loads(blind_path.read_text(encoding="utf-8")), json.loads(sealed_path.read_text(encoding="utf-8"))
    reviewed = tmp_path / "reviewed_all_correct.json"
    _write_reviewed(reviewed, original, predictions, lambda case, pred: _complete(case, pred))
    result = score.score_files(manifest_path, reviewed)
    core = result["core_probability"]
    assert core["enterprise_target_denominator"] == core["enterprise_target_correct"] == 384
    assert core["enterprise_target_accuracy"] == 1.0
    low, high = core["enterprise_target_wilson95"]
    assert 0.99 <= low < 1.0 and high == 1.0
    assert core["named_organization_correct"] == 384
    assert result["risk_enriched_separate"]["total"] == 0
    assert result["gate_enterprise_attribution_ge_99pct"]["status"] == "PASS"
    assert result["policy"]["target_rate"] == 0.99


def test_partial_review_is_incomplete_not_pass_while_individuals_count_against_target(tmp_path):
    manifest_path, blind_path, sealed_path, _ = _fixture(tmp_path)
    original, predictions = json.loads(blind_path.read_text(encoding="utf-8")), json.loads(sealed_path.read_text(encoding="utf-8"))
    partial_dir = tmp_path / "partial.json"
    count = {"n": 0}

    def only_ten(case, pred):
        if count["n"] < 10:
            _complete(case, pred)
            count["n"] += 1

    _write_reviewed(partial_dir, original, predictions, only_ten)
    res = score.score_files(manifest_path, partial_dir)
    assert res["core_probability"]["unreviewed"] == 374
    assert res["core_probability"]["enterprise_target_denominator"] == 10
    assert res["gate_enterprise_attribution_ge_99pct"]["status"] == "INCOMPLETE_REVIEW"

    mixed = tmp_path / "reviewed_mixed.json"
    counter = {"n": 0}

    def ten_nonorganizations(case, pred):
        if counter["n"] < 10:
            _complete(case, pred, kind="individual_or_nonorganization", label="Example Person")
        else:
            _complete(case, pred)
        counter["n"] += 1

    _write_reviewed(mixed, original, predictions, ten_nonorganizations)
    res = score.score_files(manifest_path, mixed)
    core = res["core_probability"]
    assert core["individual_or_nonorganization_cases"] == 10
    assert core["enterprise_cases"] == 374
    assert core["enterprise_target_denominator"] == 384
    assert core["enterprise_target_correct"] == 374
    assert core["enterprise_target_accuracy"] < 0.99
    assert core["named_organization_correct"] == 374
    assert res["gate_enterprise_attribution_ge_99pct"]["status"] == "FAIL"


def test_point_above_threshold_but_wider_interval_is_inconclusive(tmp_path):
    manifest_path, blind_path, sealed_path, _ = _fixture(tmp_path)
    original, predictions = json.loads(blind_path.read_text(encoding="utf-8")), json.loads(sealed_path.read_text(encoding="utf-8"))
    reviewed = tmp_path / "reviewed_two_wrong.json"
    counter = {"n": 0}

    def two_wrong(case, pred):
        _complete(case, pred, label="Different Company" if counter["n"] < 2 else None)
        counter["n"] += 1

    _write_reviewed(reviewed, original, predictions, two_wrong)
    result = score.score_files(manifest_path, reviewed)
    core = result["core_probability"]
    assert core["enterprise_target_correct"] == 382
    assert core["enterprise_target_accuracy"] >= 0.99
    assert core["enterprise_target_wilson95"][0] < 0.99
    assert result["gate_enterprise_attribution_ge_99pct"]["status"] == "INCONCLUSIVE_INTERVAL"


def test_tampered_context_or_prediction_hash_is_rejected(tmp_path):
    manifest_path, blind_path, sealed_path, _ = _fixture(tmp_path)
    original, predictions = json.loads(blind_path.read_text(encoding="utf-8")), json.loads(sealed_path.read_text(encoding="utf-8"))
    tampered_path = tmp_path / "tampered_context.json"
    payload = _write_reviewed(tampered_path, original, predictions, lambda case, pred: _complete(case, pred))
    payload["cases"][0]["raw_party_mention"] = "Changed Company"
    tampered_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="immutable blind field changed: raw_party_mention"):
        score.score_files(manifest_path, tampered_path)

    missing_evidence = tmp_path / "missing_evidence.json"
    payload = _write_reviewed(missing_evidence, original, predictions, lambda case, pred: _complete(case, pred))
    payload["cases"][0]["review"]["evidence_urls"] = []
    missing_evidence.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="requires non-empty evidence_urls"):
        score.score_files(manifest_path, missing_evidence)

    sealed = json.loads(sealed_path.read_text(encoding="utf-8"))
    sealed["predictions"][0]["prediction"]["name"] = "Tampered"
    sealed_path.write_text(json.dumps(sealed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="sealed predictions hash differs from manifest"):
        score.score_files(manifest_path, blind_path)
