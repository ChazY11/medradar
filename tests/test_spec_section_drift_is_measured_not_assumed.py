"""The section lineage audit must compare stored sections with the page's effective sections."""
from __future__ import annotations

import json

from medradar.radar import device_view
from tools.ops import spec_section_drift as drift


def _write_sidecar(root, ident, stored, *, version=None):
    payload = {
        "status": "text",
        "sections_parser_version": version,
        "sections": stored,
        "text_chars": 100,
    }
    (root / f"510k_summary_{ident}.json").write_text(json.dumps(payload), encoding="utf-8")


def _fake_summary(sections_by_id):
    def fake(corpus_root, ident):
        return device_view.DocumentSummary(
            ident, status="text", text_chars=100, sections=sections_by_id.get(ident, {})
        )

    return fake


def test_stale_stored_sections_and_page_effective_sections_are_counted_separately(tmp_path, monkeypatch):
    _write_sidecar(
        tmp_path,
        "K999991",
        {"indications": "The catheter is 10 mm and 20 mm long."},
        version=None,
    )
    monkeypatch.setattr(
        device_view,
        "summarise_document",
        _fake_summary(
            {
                "K999991": {"device_description": "The catheter is 7 mm long."},
            }
        ),
    )
    row = drift.compare_document(tmp_path, "K999991")
    assert row["missing"] is False
    assert row["stored_parser_version"] is None
    assert row["stored"]["count"] == 2
    assert row["effective"]["count"] == 1
    assert row["changed"] is True
    assert row["stored_sections"] == ["indications"]
    assert row["effective_sections"] == ["device_description"]


def test_aggregate_reports_both_totals_deltas_versions_and_missing_ids(tmp_path, monkeypatch):
    _write_sidecar(
        tmp_path,
        "K999991",
        {"indications": "The catheter is 10 mm and 20 mm long."},
        version=None,
    )
    _write_sidecar(
        tmp_path,
        "K999992",
        {"device_description": "The catheter is 7 mm long."},
        version=6,
    )
    monkeypatch.setattr(
        device_view,
        "summarise_document",
        _fake_summary(
            {
                "K999991": {"device_description": "The catheter is 7 mm long."},
                "K999992": {"device_description": "The catheter is 7 mm long."},
            }
        ),
    )
    report = drift.audit_corpus(tmp_path, ["K999991", "K999992", "K999993"])
    assert report["requested_documents"] == 3
    assert report["documents_scanned"] == 2
    assert report["missing_documents"] == ["K999993"]
    assert report["stored_parser_versions"] == {"6": 1, "None": 1}
    assert report["totals"]["stored"]["count"] == 3
    assert report["totals"]["effective"]["count"] == 2
    assert report["deltas_effective_minus_stored"]["count"] == -1
    assert report["changed_document_count"] == 1
    assert report["unchanged_document_count"] == 1
    assert [row["identifier"] for row in report["changed_documents"]] == ["K999991"]


def test_cli_json_output_leaves_corpus_bytes_untouched(tmp_path, monkeypatch):
    _write_sidecar(
        tmp_path,
        "K999991",
        {"indications": "The catheter is 10 mm and 20 mm long."},
        version=None,
    )
    sidecar = tmp_path / "510k_summary_K999991.json"
    before = sidecar.read_bytes()
    monkeypatch.setattr(
        device_view,
        "summarise_document",
        _fake_summary({"K999991": {"device_description": "The catheter is 7 mm long."}}),
    )
    out = tmp_path / "audit.json"
    assert drift.main(["--corpus", str(tmp_path), "--ids", "K999991", "--json-out", str(out)]) == 0
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["schema"] == drift.SCHEMA
    assert result["changed_document_count"] == 1
    assert sidecar.read_bytes() == before
