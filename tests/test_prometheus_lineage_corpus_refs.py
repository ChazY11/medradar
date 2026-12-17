"""PROMETHEUS Round 34: lineage section surfaces K numbers mentioned in archived 510(k) summary sections."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import ABSENT, PRESENT, _lineage_section


def _store():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE k510_lineage (subject_k TEXT, predicate_k TEXT, section_name TEXT)")
    return con


def test_lineage_reads_k_numbers_from_corpus_sections_including_ocr_spacing(tmp_path, monkeypatch):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    payload = {"kind": "510k_summary", "identifier": "K262248", "sections": {
        "submission_identity": "1. Primary predicate device K2 41201 2. Reference device K2 40684 3. K212265",
        "indications": "for diagnostic imaging",
    }}
    (corpus / "510k_summary_K262248.json").write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(corpus))
    con = _store()
    section = _lineage_section(con, "K262248")
    assert section.status == PRESENT
    facts = " ".join(section.facts)
    assert "K241201" in facts and "K240684" in facts and "K212265" in facts
    assert "未与血缘表核对" in facts
    assert any(e.get("table") == "corpus510k" for e in section.evidence)
    con.close()


def test_lineage_without_corpus_or_rows_stays_absent(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(tmp_path / "empty"))
    con = _store()
    assert _lineage_section(con, "K999999").status == ABSENT
    con.close()
