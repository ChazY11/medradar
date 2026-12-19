"""SHOWCASE-001 #1337: pages declare a valid favicon and /favicon.ico resolves to it."""
from __future__ import annotations

import pathlib


def test_pages_head_declares_favicon():
    from medradar.radar.pages import layout
    html = layout(title='MedRadar', body='<p>x</p>')
    assert '<link rel="icon" href="/favicon.svg" type="image/svg+xml">' in html
    assert '<link rel="apple-touch-icon" href="/favicon.svg">' in html


def test_favicon_ico_redirects_to_svg():
    root = pathlib.Path(__file__).resolve().parents[1]
    api = (root / 'medradar' / 'product' / 'api.py').read_text(encoding='utf-8')
    assert '@app.get("/favicon.ico")' in api
    assert 'RedirectResponse("/favicon.svg"' in api


def test_link_audit_knows_the_external_favicon_route():
    root = pathlib.Path(__file__).resolve().parents[1]
    audit = (root / 'tools' / 'link_audit.py').read_text(encoding='utf-8')
    assert '"/favicon.svg"' in audit
    assert 'EXTERNAL_ROUTES' in audit


def test_favicon_ico_is_allowed_by_alpha_gate():
    root = pathlib.Path(__file__).resolve().parents[1]
    gate = (root / 'medradar' / 'radar' / 'alpha_gate.py').read_text(encoding='utf-8')
    assert '"/favicon.ico"' in gate
