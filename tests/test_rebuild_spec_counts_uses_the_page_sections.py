"""Round 365 — rebuild_spec_counts must read sections the way the page does.

Round 363's rebuild read the sidecar JSON's stored `sections` directly. The page uses
`device_view.summarise_document`, which re-splits the text with the current parser when the stored
`sections_parser_version` is older than SECTION_PARSER_VERSION. Measured on a 200-sidecar sample on
production 2026-12-14: raw-sections sum 721 vs summarise_document sum 622, 25 documents differ
(K221714 raw 18 / page 0; K103385 raw 0 / page 1). The rebuild therefore wrote a table that disagreed
with the page — the round's "丢失 763" are documents whose stored sections are empty while the page's
re-split has values. This test pins the call to summarise_document.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

rebuild = pytest.importorskip("tools.rebuild_spec_counts")


def test_rebuild_reads_sections_through_summarise_document(tmp_path, monkeypatch):
    corpus = tmp_path / "corpus510k"
    corpus.mkdir()
    # stored sections empty; only the page's re-split will have a value
    (corpus / "510k_summary_K212301.json").write_text(json.dumps({
        "identifier": "K212301", "status": "text", "sections": {},
    }), encoding="utf-8")

    from medradar.radar import device_view

    def fake_summary(root, k):
        return SimpleNamespace(sections={"device_description": "The device is 13 cm long."})

    monkeypatch.setattr(device_view, "summarise_document", fake_summary)
    db = tmp_path / "radar.db"
    assert rebuild.main(["--db", str(db), "--corpus", str(corpus)]) == 0
    conn = sqlite3.connect(db)
    row = conn.execute("SELECT specs FROM spec_counts WHERE identifier='K212301'").fetchone()
    conn.close()
    assert row and row[0] >= 1, "必须用 summarise_document 的 sections，而不是 sidecar 里存的空 sections"
