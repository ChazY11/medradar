"""Optional PDFium recovery must preserve the stdlib-first and honest-failure contracts."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys
import types

import pytest

from medradar.radar.pdf import extract_text

NATIVE_TEXT = ("PDFium recovers the publisher text layer with readable English sentences. " * 12).strip()
NO_STREAM_PDF = b"%PDF-1.4\ntrailer\n<<>>\n%%EOF\n"


def _fake_pdfium(monkeypatch, text=NATIVE_TEXT, failure=None):
    calls = []

    class Page:
        def get_textpage(self):
            return self

        def get_text_bounded(self):
            return text

    class Document:
        def __init__(self, data):
            calls.append(data)
            if failure:
                raise failure

        def __iter__(self):
            return iter([Page()])

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "pypdfium2", types.SimpleNamespace(PdfDocument=Document))
    return calls


def test_failed_stdlib_extraction_can_use_pdfium_and_records_provenance(monkeypatch):
    calls = _fake_pdfium(monkeypatch)
    result = extract_text(NO_STREAM_PDF)
    assert calls and result.has_text_layer
    assert result.reason is None
    assert result.text == NATIVE_TEXT
    assert result.summary()["extractor"] == "pypdfium2/PDFium"
    assert "pdfium_fallback" in result.notes


def test_missing_or_broken_pdfium_preserves_the_original_failure(monkeypatch):
    _fake_pdfium(monkeypatch, failure=RuntimeError("native failure"))
    result = extract_text(NO_STREAM_PDF)
    assert not result.has_text_layer and result.reason == "no_content_stream"
    assert any("pdfium_fallback_failed" in note for note in result.notes)

    monkeypatch.setitem(sys.modules, "pypdfium2", None)
    result = extract_text(NO_STREAM_PDF)
    assert not result.has_text_layer and result.reason == "no_content_stream"


def test_short_or_unreadable_pdfium_text_does_not_bypass_existing_thresholds(monkeypatch):
    _fake_pdfium(monkeypatch, text="Page 1")
    assert extract_text(NO_STREAM_PDF).reason == "no_content_stream"
    _fake_pdfium(monkeypatch, text="12345 " * 100)
    assert extract_text(NO_STREAM_PDF).reason == "no_content_stream"


def test_kill_switch_and_non_pdf_or_encrypted_inputs_never_call_native_code(monkeypatch):
    calls = _fake_pdfium(monkeypatch)
    monkeypatch.setenv("MEDRADAR_PDFIUM_FALLBACK", "0")
    result = extract_text(NO_STREAM_PDF)
    assert result.reason == "no_content_stream" and not calls
    assert extract_text(b"not a pdf").reason == "not_a_pdf"
    assert extract_text(b"%PDF-1.7\n<< /Encrypt 1 0 R >>\n").reason == "encrypted"
    assert not calls


def test_stdlib_success_never_invokes_pdfium(monkeypatch):
    body = (b"BT /F1 12 Tf 72 720 Td (The existing standard-library extractor works "
            b"and must remain the first path for this document.) Tj ET")
    document = (b"%PDF-1.4\n1 0 obj\n<< /Length " + str(len(body)).encode()
                + b" >>\nstream\n" + body + b"\nendstream\nendobj\n%%EOF\n")
    _fake_pdfium(monkeypatch, failure=AssertionError("fallback must not be called"))
    result = extract_text(document, min_chars=20)
    assert result.has_text_layer and result.summary()["extractor"] == "medradar.radar.pdf/1"


@pytest.mark.skipif(importlib.util.find_spec("pypdfium2") is None, reason="optional PDFium is not installed")
def test_licensed_upstream_text_sample_is_recovered_when_sample_path_is_supplied():
    path = Path(os.environ.get("MEDRADAR_PDFIUM_SAMPLE", ""))
    if not path.is_file():
        pytest.skip("licensed upstream sample is not present in this environment")
    result = extract_text(path.read_bytes())
    assert result.has_text_layer, result.reason
    assert "Lorem ipsum dolor sit amet" in result.text
    assert result.summary()["extractor"] == "pypdfium2/PDFium"
