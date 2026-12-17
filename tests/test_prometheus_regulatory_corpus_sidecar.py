"""PROMETHEUS Round 10: regulatory_basis reads the 510(k) corpus sidecar when the reference store has no row."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import ABSENT, PRESENT, research_subject


def _reference(tmp_path):
    path = tmp_path / "reference.db"
    con = sqlite3.connect(path)
    con.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
    """)
    con.commit()
    con.close()
    return path


def _submit(tmp_path, monkeypatch, sidecar):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "510k_summary_K260821.json").write_text(json.dumps(sidecar), encoding="utf-8")
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(corpus))
    radar = tmp_path / "radar.db"
    sqlite3.connect(radar).close()
    return research_subject(radar, _reference(tmp_path), "K260821")


def test_archived_corpus_text_turns_regulatory_basis_present(tmp_path, monkeypatch):
    record = _submit(tmp_path, monkeypatch, {
        "status": "text", "http_status": 200, "text_chars": 1234,
        "sections": {"Summary": {"text": "device summary"}}, "url": "https://www.accessdata.fda.gov/x.pdf"})
    section = {s.section_id: s for s in record.sections}["regulatory_basis"]
    assert section.status == PRESENT, section.gap
    assert "corpus510k" in " ".join(section.facts)
    assert any(item.get("table") == "corpus510k" for item in section.evidence)


def test_not_published_corpus_sidecar_is_absent_not_unknown(tmp_path, monkeypatch):
    record = _submit(tmp_path, monkeypatch, {"status": "not_published", "http_status": 404, "text_chars": 0, "sections": {}})
    section = {s.section_id: s for s in record.sections}["regulatory_basis"]
    assert section.status == ABSENT
    assert "未公开" in section.gap
