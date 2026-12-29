"""Read-only gap audit against a saved official matrix."""
from __future__ import annotations

import json
import sqlite3

from tools.ops import regulatory_gap_audit as ga


def _db(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event(event_id TEXT, source_id TEXT, extra_json TEXT)")
    rows = [
        ("e1", "openfda_recall", {"recall_number": "Z-2"}),
        ("e2", "openfda_recall", {"recall_number": "Z-2"}),  # duplicate official id
        ("e3", "openfda_recall", {"recall_number": "Z-9"}),  # not in matrix
        ("e4", "openfda_510k", {"k_number": "K1"}),
        ("e5", "openfda_pma", {"pma_number": "P1", "supplement_number": "S1"}),
        ("e6", "openfda_pma", {"pma_number": "P1"}),          # different supplement, not in matrix
        ("e7", "openfda_recall", {"other": "x"}),             # no official id
        ("e8", "openfda_510k", "{broken"),                    # malformed JSON
        ("e9", "sec_edgar", {"accession": "0001-26-000001"}), # out of audit scope
    ]
    for eid, src, extra in rows:
        raw = extra if isinstance(extra, str) else json.dumps(extra)
        con.execute("INSERT INTO intel_event VALUES (?,?,?)", (eid, src, raw))
    con.commit()
    con.close()


def _matrix():
    return {
        "schema": "fixture", "generated_for_date": "2026-12-29",
        "cases": [
            {"source": "openfda_recall", "official_id": "Z-1", "medradar_found": True},
            {"source": "openfda_recall", "official_id": "Z-2", "medradar_found": False},
            {"source": "openfda_510k", "official_id": "K1", "medradar_found": True},
            {"source": "openfda_510k", "official_id": "K2", "medradar_found": False},
            {"source": "openfda_pma", "official_id": "P1/S1", "medradar_found": False},
            {"source": "openfda_pma", "official_id": "P1/S2", "medradar_found": True},
            {"source": "other_source", "official_id": "X", "medradar_found": True},
        ],
    }


def test_gap_counts_duplicates_and_delta_without_writing(tmp_path):
    db = tmp_path / "radar.db"
    _db(db)
    before = db.read_bytes()
    report = ga.audit(db, _matrix())
    assert db.read_bytes() == before
    assert report["db_mode"] == "ro"
    r = report["sources"]["openfda_recall"]
    assert (r["official_unique"], r["present_unique"], r["missing_count"]) == (2, 1, 1)
    assert r["coverage_pct"] == 50.0 and r["missing_ids"] == ["Z-1"]
    assert r["event_rows_for_official_ids"] == 2 and r["excess_event_rows"] == 1
    assert r["duplicate_official_ids"] == ["Z-2"]
    assert r["present_ids_not_in_matrix"] == ["Z-9"]
    assert r["unidentified_rows"] == 1 and r["invalid_json_rows"] == 0
    assert r["delta_vs_recorded_matrix"] == {
        "newly_present_since_matrix": 1, "still_missing_since_matrix": 0, "regressed_since_matrix": 1}
    k = report["sources"]["openfda_510k"]
    assert (k["present_unique"], k["missing_count"], k["invalid_json_rows"]) == (1, 1, 1)
    p = report["sources"]["openfda_pma"]
    assert (p["present_unique"], p["missing_count"]) == (1, 1)
    assert p["present_ids_not_in_matrix"] == ["P1"]
    assert report["totals"] == {
        "official_unique": 6, "present_unique": 3, "missing_count": 3,
        "coverage_pct": 50.0, "event_rows_for_official_ids": 4, "excess_event_rows": 1,
        "missing_by_source": {"openfda_recall": 1, "openfda_510k": 1, "openfda_pma": 1},
    }


def test_cli_writes_only_requested_report_and_rejects_bad_inputs(tmp_path, capsys):
    db = tmp_path / "radar.db"
    _db(db)
    matrix = tmp_path / "matrix.json"
    matrix.write_text(json.dumps(_matrix()), encoding="utf-8")
    out = tmp_path / "out.json"
    assert ga.main(["--db", str(db), "--matrix", str(matrix), "--out", str(out)]) == 0
    text = capsys.readouterr().out
    assert "TOTAL" in text and "missing 3" in text
    assert json.loads(out.read_text(encoding="utf-8"))["totals"]["missing_count"] == 3
    bad = tmp_path / "bad.json"
    bad.write_text('{"cases": []}', encoding="utf-8")
    try:
        ga.main(["--db", str(db), "--matrix", str(bad)])
    except ValueError as err:
        assert "non-empty cases" in str(err)
    else:
        raise AssertionError("empty matrix must fail")
