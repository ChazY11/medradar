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
