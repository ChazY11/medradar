"""PHASE II: export links must URL-encode the query (spaces and & broke downloads).

Measured 2026-12-23 on production: the company page emitted
  /download?kind=company&format=md&q=Shenzhen Comen Medical Instruments Co., Ltd.
with raw spaces, and Drägerwerk AG & Co. KGaA was truncated at the first '&'.
"""
from __future__ import annotations
from pathlib import Path


def test_export_links_encode_the_query_value():
    src = (Path(__file__).resolve().parents[1] / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'kind=company&format=md&q={esc(quote(str(name)))}' in src
    assert 'kind=device&format=md&q={esc(quote(str(query)))}' in src
    assert 'kind=paper&format=md&q={esc(quote(str(paper_id)))}' in src
    assert "kind=compare&format=md&q={esc(quote(','.join(" in src
    # the old unencoded shapes must be gone
    assert 'kind=company&format=md&q={esc(name)}' not in src
    assert 'kind=device&format=md&q={esc(query)}' not in src
