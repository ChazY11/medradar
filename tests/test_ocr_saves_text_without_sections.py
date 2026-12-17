from __future__ import annotations

import json
from pathlib import Path

from tools import ocr_scanned_summaries as ocr


def test_ocr_text_without_a_recognised_heading_is_still_saved(tmp_path: Path, monkeypatch):
    sidecar = tmp_path / "510k_summary_K000001.json"
    sidecar.write_text(json.dumps({
        "status": "text", "sections": {}, "url": "https://example.test/K000001.pdf",
        "pdf": {"has_text_layer": False},
    }), encoding="utf-8")
    sidecar.with_suffix(".txt").write_text("noise", encoding="utf-8")
    monkeypatch.setattr(ocr, "_cached_pdf", lambda url, cache: sidecar)
    monkeypatch.setattr(ocr, "_ocr_pdf", lambda pdf, pages, dpi, workdir:
                        "Readable OCR text with no known section heading at all. " * 6)

    outcome = ocr.ocr_one(sidecar, cache=tmp_path, pages=1, dpi=100, dry=False)

    assert outcome == "ocred_no_sections"
    payload = json.loads(sidecar.read_text(encoding="utf-8"))
    assert payload["text_source"] == "ocr"
    assert payload["sections"] == {}
    assert "Readable OCR text" in sidecar.with_suffix(".txt").read_text(encoding="utf-8")


def test_a_saved_short_ocr_reading_with_provenance_is_not_retried(tmp_path: Path):
    txt = tmp_path / "short.txt"
    txt.write_text("x" * 94, encoding="utf-8")
    saved = {"status": "text", "text_source": "ocr", "text_chars": 94,
             "ocr_pages": 2, "ocr_dpi": 150, "sections": {}}
    assert ocr._needs_ocr(saved, txt) is False
    legacy_claim = {"status": "text", "text_source": "ocr", "text_chars": 0,
                    "sections": {}, "pdf": {"has_text_layer": False}}
    assert ocr._needs_ocr(legacy_claim, txt) is True


def test_a_pdf_portfolio_notice_is_not_sent_to_ocr(tmp_path: Path):
    txt = tmp_path / "portfolio.txt"
    txt.write_text("For the best experience, open this PDF portfolio in Acrobat", encoding="utf-8")
    payload = {"status": "text", "text_source": "text", "text_chars": 94,
               "sections": {}, "pdf": {"has_text_layer": False}}
    assert ocr._needs_ocr(payload, txt) is False


def test_a_saved_ocr_text_without_sections_is_shown_as_a_labelled_section(tmp_path: Path):
    from medradar.radar import device_view

    sidecar = tmp_path / "510k_summary_K000001.json"
    sidecar.write_text(json.dumps({"status": "text", "identifier": "K000001",
        "text_source": "ocr", "text_chars": 420, "sections": {},
        "pdf": {"has_text_layer": False}}), encoding="utf-8")
    sidecar.with_suffix(".txt").write_text("Readable OCR text for a scanned 510k summary. " * 8, encoding="utf-8")
    summary = device_view.summarise_document(tmp_path, "K000001")
    assert "ocr_full_text" in summary.sections, summary
    assert "Readable OCR text" in summary.sections["ocr_full_text"]
    assert summary.text_source == "ocr"
